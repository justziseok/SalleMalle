# FinBERT 파인튜닝 계획서

## 1. 요약

`snunlp/KR-FinBert-SC` 모델의 한국어 금융 뉴스 감성 분류 성능을 개선하기 위해,
듀얼 추론(FinBERT + Qwen2.5-7B)으로 수집된 하드 샘플(~50만 건) + 별도 뉴스 데이터(~8만 건)를 활용하여
파인튜닝 -> 양자화 -> 서빙 교체까지의 전체 파이프라인을 구축한다.

**모든 구현은 이 디렉토리(`2_news_pipeline/`)에서 수행하며, GPU 서버에서 실행한다.**

---

## 2. 현재 상태

| 항목 | 현재 |
|------|------|
| 모델 | `snunlp/KR-FinBert-SC` (pretrained, 3-class) |
| 하드 샘플 | ~50만 건 (JSONL + 처리된 CSV, `1_data_pipeline/news/gpu/output/`) |
| 별도 뉴스 데이터 | ~8만 건 (CSV/JSONL, 중복 있을 수 있음) |
| 하드 샘플 수집 방법 | GPU 서버에서 vLLM(Qwen2.5-7B-Instruct) + FinBERT 듀얼 추론 (`1_data_pipeline/news/gpu/backfill_keywords.ipynb`) |
| GPU | SSAFY 공용 서버 (VRAM 45GB) / 로컬 RTX 5060 |
| 파인튜닝 코드 | 없음 |
| 양자화 코드 | 없음 |

**관련 파일:**
- 감성 분석기 (서빙): `1_data_pipeline/news/processors/sentiment_analyzer.py`
- 하드 샘플 수집 노트북: `1_data_pipeline/news/gpu/backfill_keywords.ipynb`

### 2.1 하드 샘플 JSONL 레코드 구조 (실제)

```json
{
  "title": "삼성전자, 반도체 실적 호조에 주가 상승",
  "body": "삼성전자가 3분기 반도체 부문 영업이익이...",
  "code": "005930",
  "date": "2025-01-15",
  "finbert_label": "POSITIVE",
  "finbert_score": 0.82,
  "llm_label": "NEGATIVE",
  "llm_score": 0.91,
  "is_label_mismatch": true,
  "is_low_conf_finbert": false,
  "is_low_conf_llm": false
}
```

하드 샘플 판정 기준 (OR, threshold=0.7):
- `is_label_mismatch`: FinBERT 라벨 != Qwen 라벨
- `is_low_conf_finbert`: FinBERT confidence < 0.7
- `is_low_conf_llm`: Qwen confidence < 0.7

---

## 3. 데이터 전처리 및 분할 전략

### 3.1 3-Tier 품질 기반 샘플링

50만 건 하드 샘플을 전부 쓰면 Qwen pseudo-label 노이즈가 누적되고 학습 시간만 늘어난다.
기존 플래그 조합으로 Tier를 나누고, 품질 높은 데이터 위주로 선별한다.

```
             Qwen 확신도 (llm_score)
         높 (>=0.85)       낮 (<0.85)
       ┌───────────────┬───────────────┐
불일치  │  Gold (60%)   │  Bronze (10%) │  <- is_label_mismatch=True
       │  가장 가치있음   │  둘 다 모름     │
       ├───────────────┼───────────────┤
일치    │  Silver (30%) │  Bronze (10%) │  <- is_label_mismatch=False
(저신뢰)│  맞지만 불확실   │  진짜 애매함     │
       └───────────────┴───────────────┘
```

| Tier | 조건 (기존 플래그) | 의미 | Train 비중 |
|------|-------------------|------|-----------|
| **Gold** | `is_label_mismatch=True` AND `llm_score >= 0.85` | Qwen이 확신하는데 FinBERT가 틀림 -- 정답이 명확한 교정 데이터 | 60% |
| **Silver** | `is_label_mismatch=False` AND `is_low_conf_finbert=True` AND `llm_score >= 0.85` | 답은 같지만 FinBERT가 불확실 -- 확신 강화 데이터 | 30% |
| **Bronze** | `llm_score < 0.85` | 양쪽 다 불확실 -- 소량만 포함하여 경계 학습 | 10% |

**각 Tier 내 추가 필터링:**
1. **클래스 균형 샘플링**: POSITIVE : NEGATIVE : NEUTRAL = 1:1:1 목표 (부족한 클래스는 전량 사용, 과다 클래스 다운샘플링)
2. **시간 균등 분포**: 월별로 균등하게 뽑아서 특정 시기 편향 방지
3. **종목 다양성**: 종목당 상한선 (예: 최대 200건) -- 특정 종목 편향 방지
4. **제목 중복 제거**: title 기준 dedup (동일/유사 기사 제거)

### 3.2 라벨링 전략 (Hybrid)

| 데이터셋 | 라벨링 방식 | 이유 |
|----------|------------|------|
| **Train** | Qwen 라벨(`llm_label`)을 pseudo-label로 사용 | 대량 자동 라벨링, LLM이 문맥 이해력이 더 높음 |
| **Valid** | Qwen 라벨 사용 + 노이즈 필터링 (`llm_score >= 0.85`) | 학습 중 모니터링용, 일정 품질이면 충분 |
| **Test** | **수동 검증** (최소 300~500건) | 모델 성능의 진짜 지표, 반드시 사람이 확인 |

### 3.3 예상 최종 데이터 수량

| 소스 | Tier | 50만 건 중 예상 | 샘플링 후 |
|------|------|----------------|----------|
| 하드 샘플 | Gold | ~15만 (30%) | ~5만 선별 |
| 하드 샘플 | Silver | ~20만 (40%) | ~2.5만 선별 |
| 하드 샘플 | Bronze | ~15만 (30%) | ~0.8만 선별 |
| **하드 소계** | | | **~8.3만** |
| 일치 샘플 (easy) | -- | 별도 (8만건 뉴스에서 추출) | ~2~3만 혼합 |
| **최종 Train** | | | **~10만 건** |

8만 건 별도 뉴스 데이터 활용:
- `backfill_keywords.ipynb` 파이프라인을 동일하게 실행 -> 일치 + 고신뢰 샘플 추출
- 이 "easy 샘플"을 Train에 혼합하여 **기존에 잘 맞추던 케이스의 성능 유지**

### 3.4 데이터 분할 비율

최종 선별 데이터 ~10만 건 기준:

| 데이터셋 | 비율 | 예상 건수 | 목적 |
|----------|------|----------|------|
| Train | 70% | ~7만 건 | 모델 학습 |
| Valid | 15% | ~1.5만 건 | 하이퍼파라미터 튜닝, Early Stopping |
| Test | 15% | ~1.5만 건 (이 중 300~500건 수동 검증) | 최종 성능 평가 |

### 3.5 오버피팅 방지를 위한 데이터 분할 원칙

1. **시간 기반 분할 (Temporal Split)** -- 가장 중요
   - `date` 필드 기준 날짜순 정렬 후 앞쪽 70%를 Train, 중간 15%를 Valid, 최근 15%를 Test
   - 이유: 뉴스는 시계열 데이터. 랜덤 분할하면 미래 데이터로 학습하는 data leakage 발생

2. **클래스 균형 (Stratified)**
   - 각 split 내에서 POSITIVE/NEGATIVE/NEUTRAL 비율이 유사하도록 보장
   - 특정 클래스가 극단적으로 적으면 해당 클래스 오버샘플링 고려

3. **동일 종목 뉴스 누출 방지**
   - 같은 종목(`code`)의 유사 뉴스가 Train과 Test에 동시에 들어가면 안 됨
   - `title` 기반 중복 제거 후 분할

4. **하드 샘플 Tier 균형**
   - Gold/Silver/Bronze 유형별로 각 split에 골고루 배분 (stratified by tier)

### 3.6 토큰화

```python
tokenizer = AutoTokenizer.from_pretrained("snunlp/KR-FinBert-SC")

# 입력 형식: "[CLS] 제목 [SEP] 본문 [SEP]"  (페어 인코딩)
encoded = tokenizer(
    titles,           # 제목 (text_a) -- JSONL "title" 필드
    bodies,           # 본문 (text_b) -- JSONL "body" 필드
    max_length=512,
    truncation=True,
    padding="max_length",
    return_tensors="pt",
)
```

**페어 인코딩 사용 이유:**
- 현재 서빙 코드는 `f"{title} {body[:250]}"` 단일 문자열 -- 제목과 본문의 경계가 모호
- 하드 샘플 JSONL에 `title`과 `body` 필드가 분리되어 있으므로 페어 인코딩 적용 용이
- 파인튜닝 시 `(title, body)` 페어로 입력하면 BERT가 제목/본문 관계를 더 잘 학습
- 추론 시(`sentiment_analyzer.py`)에도 동일하게 페어 입력으로 변경 필요

---

## 4. 파인튜닝 방법

### 4.1 추천 방법: Full Fine-tuning + Gradual Unfreezing

BERT-base 크기(~110M params)는 LoRA 같은 PEFT 없이도 45GB VRAM에서 충분히 Full Fine-tuning 가능.

| 방법 | 장단점 | 권장 여부 |
|------|--------|----------|
| **Full Fine-tuning** | 모든 레이어 업데이트, 성능 최대화. BERT-base 크기에서 충분히 가능 | **권장** |
| LoRA/PEFT | 파라미터 효율적이지만 BERT-base에서는 이점 적음 | 불필요 |
| Feature Extraction (freeze) | 마지막 레이어만 학습. 빠르지만 성능 제한적 | 비권장 |

### 4.2 학습 하이퍼파라미터

```python
training_args = {
    "learning_rate": 2e-5,          # BERT 파인튜닝 표준 범위 (1e-5 ~ 5e-5)
    "num_train_epochs": 5,          # Early stopping으로 자동 조절
    "per_device_train_batch_size": 32,   # 45GB VRAM이면 충분
    "per_device_eval_batch_size": 64,
    "warmup_ratio": 0.1,            # 전체의 10% 워밍업
    "weight_decay": 0.01,           # L2 정규화
    "lr_scheduler_type": "cosine",  # cosine annealing
    "fp16": True,                   # mixed precision (메모리 절약 + 속도 향상)

    # Early Stopping
    "eval_strategy": "steps",
    "eval_steps": 100,
    "save_strategy": "steps",
    "save_steps": 100,
    "load_best_model_at_end": True,
    "metric_for_best_model": "f1_macro",
    "early_stopping_patience": 3,   # 3번 연속 개선 없으면 중단
}
```

### 4.3 Gradual Unfreezing (권장)

오버피팅 방지 + 성능 극대화를 위한 단계별 레이어 해동:

1. **Phase 1 (1 epoch)**: Classifier head만 학습 (BERT 전체 freeze)
2. **Phase 2 (1 epoch)**: 마지막 2개 Transformer 레이어 + head 학습
3. **Phase 3 (3 epochs)**: 전체 모델 학습 (낮은 LR: 1e-5)

이유: pretrained 지식을 보존하면서 도메인 적응. 하드 샘플은 모델이 이미 틀린 데이터이므로 급격한 업데이트는 catastrophic forgetting 유발.

### 4.4 오버피팅 방지 기법 종합

| 기법 | 설정 | 효과 |
|------|------|------|
| Early Stopping | patience=3, metric=f1_macro | 가장 효과적 |
| Weight Decay | 0.01 | L2 정규화 |
| Warmup | 10% steps | 초반 불안정 방지 |
| Dropout | 0.1~0.2 (기본값 유지) | 과적합 방지 |
| Label Smoothing | 0.1 | pseudo-label 노이즈 완화 |
| Mixed Precision (FP16) | True | 정규화 효과 + 속도 |
| Gradual Unfreezing | 3단계 | pretrained 지식 보존 |

### 4.5 평가 지표

| 지표 | 목적 |
|------|------|
| **F1-macro** (primary) | 클래스 불균형에 robust한 주 지표 |
| Accuracy | 전체 정확도 참고용 |
| Per-class Precision/Recall | 클래스별 약점 파악 |
| Confusion Matrix | 어떤 클래스 간 혼동이 심한지 시각화 |

---

## 5. 양자화 전략

파인튜닝된 모델을 서빙 환경에 맞게 경량화.

### 5.1 추천: Dynamic INT8 양자화 (PyTorch native)

```python
import torch

quantized_model = torch.quantization.quantize_dynamic(
    model,
    {torch.nn.Linear},  # Linear 레이어만 양자화
    dtype=torch.qint8,
)
```

| 양자화 방법 | 모델 크기 | 속도 향상 | 정확도 손실 | 난이도 |
|------------|----------|----------|-----------|--------|
| **Dynamic INT8** (PyTorch) | ~50% 감소 | 1.5~2x (CPU) | 1% 미만 | 쉬움 |
| Static INT8 | ~50% 감소 | 2~3x | 1~2% | 중간 |
| ONNX Runtime INT8 | ~50% 감소 | 2~3x | 1% 미만 | 중간 |
| BitsAndBytes 4-bit | ~75% 감소 | GPU에서 효과적 | 2~3% | 쉬움 |

### 5.2 양자화 후 검증

- 양자화 전후 Test set F1-macro 비교 (허용 범위: 1% 이내 하락)
- 추론 속도 벤치마크 (latency per batch)
- 모델 크기 비교 (MB)

### 5.3 서빙 환경별 권장

| 환경 | 양자화 방법 | 이유 |
|------|------------|------|
| GPU 서빙 (SSAFY 서버) | FP16 또는 BitsAndBytes INT8 | GPU에서는 FP16이 이미 빠름 |
| CPU 서빙 (Docker) | Dynamic INT8 또는 ONNX INT8 | CPU에서 확실한 속도 이점 |
| 경량 배포 | ONNX + INT8 | 최대 경량화 |

---

## 6. 구현 단계 (Implementation Steps)

### Step 0: 8만 건 별도 뉴스 데이터 처리 (선행)
- **파일**: `1_data_pipeline/news/gpu/backfill_keywords.ipynb` (기존 재사용)
- 8만 건 CSV/JSONL을 기존 파이프라인(vLLM Qwen + FinBERT)으로 듀얼 추론 실행
- 결과에서 일치 + 고신뢰 샘플(`is_hard_sample=False` AND `llm_score >= 0.85`)을 "easy 샘플"로 추출

### Step 1: 데이터 전처리 스크립트
- **파일**: `2_news_pipeline/prepare_finetune_data.py` (신규)
- 하드 샘플 JSONL/CSV 로드
- 3-Tier 품질 분류 (Gold/Silver/Bronze, 기존 플래그 조합)
- Tier별 샘플링 (클래스 균형 + 시간 균등 + 종목 다양성 + title dedup)
- easy 샘플 혼합 (8만 건 처리 결과에서)
- 시간 기반 Train/Valid/Test 분할 -> 토큰화 -> HuggingFace Dataset 형식 저장
- 클래스 분포 및 Tier 분포 통계 출력

### Step 2: 파인튜닝 스크립트
- **파일**: `2_news_pipeline/finetune_finbert.py` (신규)
- HuggingFace Trainer API 기반
- Gradual Unfreezing + Early Stopping
- Label Smoothing + FP16
- TensorBoard 로깅

### Step 3: 양자화 스크립트
- **파일**: `2_news_pipeline/quantize_finbert.py` (신규)
- Dynamic INT8 양자화
- 양자화 전후 성능 비교 리포트
- ONNX 변환 (선택)

### Step 4: 평가 스크립트
- **파일**: `2_news_pipeline/evaluate_finbert.py` (신규)
- Test set 평가 (F1-macro, confusion matrix, per-class metrics)
- 원본 모델 vs 파인튜닝 모델 vs 양자화 모델 비교

### Step 5: 서빙 코드 교체
- **파일**: `1_data_pipeline/news/processors/sentiment_analyzer.py` (수정)
- `FinBERTAnalyzer.__init__`에서 파인튜닝된 모델 경로를 로드하도록 변경
- 페어 인코딩 (`title`, `body`) 입력 방식으로 변경
- 양자화 모델 로드 옵션 추가

### Step 6: 수동 Test Set 검증
- Test set 300~500건 수동 라벨링 도구/스프레드시트 준비
- 수동 라벨 vs 모델 예측 비교 최종 평가

---

## 7. Acceptance Criteria (테스트 가능한 완료 기준)

| # | 기준 | 측정 방법 |
|---|------|----------|
| AC-1 | Train/Valid/Test 시간 기반 분할이 data leakage 없이 완료됨 | 분할 후 날짜 범위 겹침 없음 확인 |
| AC-2 | 3-Tier 품질 분류 및 `llm_score >= 0.85` 필터링 적용됨 | Tier별 건수 + 필터링 전후 건수 로그 확인 |
| AC-3 | 클래스 분포가 각 split에서 유사함 | 분포 통계 출력, 편차 < 10% |
| AC-4 | 파인튜닝 후 F1-macro가 baseline 대비 >= 5% 향상 | Test set 평가 리포트 |
| AC-5 | Early Stopping이 정상 동작함 | 학습 로그에서 patience 발동 확인 |
| AC-6 | 양자화 후 F1-macro 하락이 1% 이내 | 양자화 전후 비교 리포트 |
| AC-7 | 양자화 모델 크기가 원본 대비 50%+ 감소 | 파일 크기 비교 |
| AC-8 | 서빙 코드에서 파인튜닝 모델 정상 로드 및 추론 | `sentiment_analyzer.py` 테스트 실행 |
| AC-9 | 수동 검증 Test set 300건+ 라벨링 완료 | 라벨링 파일 건수 확인 |

---

## 8. 리스크 및 완화

| 리스크 | 확률 | 영향 | 완화 방안 |
|--------|------|------|----------|
| Qwen pseudo-label 노이즈로 학습 품질 저하 | 중 | 중 | 3-Tier 필터링 (Gold/Silver/Bronze), `llm_score >= 0.85` 기준, label smoothing (0.1) |
| 하드 샘플만으로 학습하면 일반 샘플 성능 하락 | 중 | 높 | **8만 건 별도 뉴스에서 일치 샘플(easy) 추출하여 Train에 혼합** |
| 클래스 불균형 (NEUTRAL 과다) | 높 | 중 | Tier별 클래스 균형 샘플링 + class weight 또는 focal loss |
| Catastrophic forgetting | 낮 | 높 | Gradual Unfreezing + 낮은 LR |
| 양자화 후 성능 급락 | 낮 | 중 | Dynamic INT8은 안정적, 문제 시 FP16 서빙 |
| Qwen 7B 라벨 품질 편차 | 중 | 중 | Test set 수동 검증으로 실제 품질 측정, 필요 시 `llm_score` 임계값 조정 |

**특히 중요한 리스크: 하드 샘플만 학습 문제**
- 하드 샘플만으로 학습하면 모델이 "어려운 케이스"에만 적응하여, 기존에 잘 맞추던 쉬운 케이스의 성능이 떨어질 수 있음
- **완화**: 8만 건 별도 뉴스 데이터를 `backfill_keywords.ipynb` 파이프라인으로 처리 -> 일치 + 고신뢰 샘플을 Train에 20~30% 혼합
- 이렇게 하면 전체 분포를 유지하면서 어려운 케이스를 보강하는 효과

---

## 9. 검증 절차

1. **데이터 검증**: 분할 후 날짜 범위, 클래스 분포, 중복 여부 체크
2. **학습 검증**: Training loss 감소 + Validation loss 수렴 확인 (TensorBoard)
3. **모델 검증**: Test set F1-macro baseline 비교
4. **양자화 검증**: 양자화 전후 성능/크기/속도 비교
5. **통합 검증**: `sentiment_analyzer.py`에서 파인튜닝 모델로 교체 후 배치 실행

---

## 10. 디렉토리 구조

```
2_news_pipeline/
  FINBERT_FINETUNE_PLAN.md    # 이 계획서
  prepare_finetune_data.py    # Step 1: 데이터 전처리 & 분할
  finetune_finbert.py         # Step 2: 파인튜닝 학습
  quantize_finbert.py         # Step 3: 양자화
  evaluate_finbert.py         # Step 4: 평가 & 비교
  data/                       # (gitignored) 전처리된 학습 데이터
    train.jsonl
    valid.jsonl
    test.jsonl
  models/                     # (gitignored) 모델 체크포인트
    finbert-finetuned/
    finbert-quantized/
```