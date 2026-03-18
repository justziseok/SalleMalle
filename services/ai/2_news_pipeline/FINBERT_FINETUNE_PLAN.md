# FinBERT 파인튜닝 계획서

## 1. 요약

`snunlp/KR-FinBert-SC` 모델의 한국어 금융 뉴스 감성 분류 성능을 개선하기 위해,
듀얼 추론(FinBERT + Qwen2.5-7B)으로 수집된 데이터(~75만 건)에서
**FinBERT 우선 하이브리드 라벨링** 전략으로 학습 데이터를 구성하고
파인튜닝 -> 양자화 -> 서빙 교체까지의 전체 파이프라인을 구축한다.

**모든 구현은 이 디렉토리(`2_news_pipeline/`)에서 수행하며, GPU 서버에서 실행한다.**

---

## 2. 현재 상태

| 항목 | 현재 |
|------|------|
| 모델 | `snunlp/KR-FinBert-SC` (pretrained, 3-class) |
| 듀얼 추론 데이터 | ~75만 건 (JSONL + 처리된 CSV) |
| 별도 뉴스 데이터 | ~8만 건 (CSV/JSONL, 중복 있을 수 있음) |
| 듀얼 추론 방법 | GPU 서버에서 vLLM(Qwen2.5-7B-Instruct) + FinBERT (`backfill_keywords.ipynb`) |
| GPU | SSAFY 공용 서버 (VRAM 45GB) / 로컬 RTX 5060 |
| 파인튜닝 코드 | `finetune_finbert.ipynb` (완성) |
| 데이터 준비 코드 | `prepare_finetune_data.ipynb` (완성) |
| 양자화 코드 | `quantize_finbert.ipynb` (완성) |

**관련 파일:**
- 감성 분석기 (서빙): `1_data_pipeline/news/processors/sentiment_analyzer.py`
- 듀얼 추론 노트북: `1_data_pipeline/news/gpu/backfill_keywords.ipynb`
- 라벨 비교 분석: `LABEL_COMPARISON.md`

### 2.1 듀얼 추론 레코드 구조 (실제)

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

---

## 3. 라벨링 전략: FinBERT 우선 하이브리드

### 3.1 배경: Qwen pseudo-label 전면 신뢰의 한계

Claude 100건 독립 검증(`LABEL_COMPARISON.md`) 결과:

| 비교 | 일치율 |
|------|--------|
| Claude vs FinBERT | **75%** |
| Claude vs Qwen | 65% |
| 불일치 시 Claude == FinBERT | 57.5% |
| 불일치 시 Claude == Qwen | 37.5% |

**Qwen이 FinBERT보다 항상 낫다는 가정은 성립하지 않는다.**
특히 Qwen은 POSITIVE 편향(종목 무관 기사도 POSITIVE로 분류)이 존재.

### 3.2 하이브리드 라벨 선택 규칙

```
             FinBERT 신뢰도
         고 (>=0.85)    중 (0.7~0.85)    저 (<0.7)
       ┌──────────────┬──────────────┬──────────────┐
일치    │  consensus   │  consensus   │  Qwen 고신뢰  │
       │  합의 라벨     │  합의 라벨     │  → qwen_assist│
       ├──────────────┼──────────────┼──────────────┤
불일치  │ finbert_high │ finbert_mid  │  Qwen 고신뢰  │
       │  FinBERT 라벨  │  FinBERT 라벨  │  → qwen_assist│
       ├──────────────┼──────────────┼──────────────┤
양쪽    │              │              │ neutral_boost│
NEUTRAL │              │              │ (합의 NEUTRAL) │
       ├──────────────┼──────────────┼──────────────┤
나머지  │              │              │  excluded    │
       │              │              │  (제외)       │
       └──────────────┴──────────────┴──────────────┘
```

| Tier | 조건 | 라벨 소스 | 근거 |
|------|------|----------|------|
| **consensus** | 양쪽 일치 + 한쪽 이상 신뢰도 있음 | 합의 라벨 | Claude 97.5% 동의, 가장 안전 |
| **finbert_high** | FinBERT conf >= 0.85 (불일치 포함) | FinBERT 라벨 | 고신뢰 구간에서 매우 정확 |
| **qwen_assist** | FinBERT conf < 0.7 + Qwen conf >= 0.85 | Qwen 라벨 | FinBERT가 확신 못하면 Qwen이 나음 |
| **finbert_mid** | 불일치 + FinBERT conf 0.7~0.85 | FinBERT 라벨 | Claude가 57.5% FinBERT 편 |
| **neutral_boost** | 양쪽 다 NEUTRAL (저신뢰 포함) | NEUTRAL | 클래스 균형 보충용 |
| **excluded** | 나머지 (양쪽 저신뢰 + 불일치) | 제외 | 노이즈 |

### 3.3 이전 전략과의 비교

| 항목 | 이전 (Qwen 전면 신뢰) | 현재 (FinBERT 우선 하이브리드) |
|------|---------------------|---------------------------|
| 라벨 소스 | 모든 건에 `llm_label` 사용 | 조건부 선택 (합의 > FinBERT > Qwen) |
| POSITIVE 비율 | **78%** (Qwen 편향 반영) | **40%** (다운샘플링) |
| NEUTRAL 비율 | 4.8% (거의 없음) | **30%** (neutral_boost 보충) |
| 노이즈 처리 | Bronze tier 포함 (10%) | 양쪽 저신뢰 완전 제외 |
| Gold tier 정의 | "불일치 + Qwen 확신" = Qwen 맹신 | 제거됨 → finbert_high/mid로 대체 |

### 3.4 클래스 균형 목표

| 클래스 | 이전 비율 | 목표 비율 |
|--------|----------|----------|
| POSITIVE | 78.0% | **40%** |
| NEGATIVE | 18.0% | **30%** |
| NEUTRAL | 4.1% | **30%** |

NEUTRAL 전량 기준으로 전체 규모를 산출하고, POSITIVE를 다운샘플링.
NEGATIVE가 부족하면 NEGATIVE 전량 기준으로 재조정.

### 3.5 데이터 분할

| 데이터셋 | 비율 | 목적 |
|----------|------|------|
| Train | 70% | 모델 학습 |
| Valid | 15% | 하이퍼파라미터 튜닝, Early Stopping |
| Test | 15% | 최종 성능 평가 |

**시간 기반 분할 (Temporal Split)**: `date` 필드 기준 날짜순 정렬 후 분할.
랜덤 분할하면 미래 데이터로 학습하는 data leakage 발생하므로 반드시 시간 기반.

### 3.6 토큰화

```python
tokenizer = AutoTokenizer.from_pretrained("snunlp/KR-FinBert-SC")

# 입력 형식: title + body[:250] 단일 문자열 (기존 서빙과 동일)
encoded = tokenizer(
    [f"{title} {body[:250]}" for title, body in zip(titles, bodies)],
    max_length=512,
    truncation=True,
    padding="max_length",
)
```

---

## 4. 파인튜닝 방법

### 4.1 Full Fine-tuning + Gradual Unfreezing

BERT-base 크기(~110M params)는 LoRA 같은 PEFT 없이도 45GB VRAM에서 충분히 Full Fine-tuning 가능.

### 4.2 Gradual Unfreezing (3단계)

1. **Phase 1 (1 epoch)**: Classifier head만 학습 (BERT 전체 freeze), lr=5e-4
2. **Phase 2 (1 epoch)**: 마지막 2개 Transformer 레이어 + head 학습, lr=2e-5
3. **Phase 3 (3 epochs)**: 전체 모델 학습, lr=1e-5, Early Stopping

### 4.3 오버피팅 방지 기법 종합

| 기법 | 설정 | 효과 |
|------|------|------|
| Early Stopping | patience=3, metric=f1_macro | 가장 효과적 |
| Weight Decay | 0.01 | L2 정규화 |
| Warmup | 10% steps | 초반 불안정 방지 |
| Dropout | 0.1~0.2 (기본값 유지) | 과적합 방지 |
| Label Smoothing | 0.1 | pseudo-label 노이즈 완화 |
| Mixed Precision (FP16) | True | 정규화 효과 + 속도 |
| Gradual Unfreezing | 3단계 | pretrained 지식 보존 |

### 4.4 평가 지표

| 지표 | 목적 |
|------|------|
| **F1-macro** (primary) | 클래스 불균형에 robust한 주 지표 |
| Accuracy | 전체 정확도 참고용 |
| Per-class Precision/Recall | 클래스별 약점 파악 |
| Confusion Matrix | 어떤 클래스 간 혼동이 심한지 시각화 |

---

## 5. 양자화 전략

### 5.1 Dynamic INT8 양자화 (PyTorch native)

```python
quantized_model = torch.quantization.quantize_dynamic(
    model,
    {torch.nn.Linear},
    dtype=torch.qint8,
)
```

| 양자화 방법 | 모델 크기 | 속도 향상 | 정확도 손실 | 난이도 |
|------------|----------|----------|-----------|--------|
| **Dynamic INT8** (PyTorch) | ~50% 감소 | 1.5~2x (CPU) | 1% 미만 | 쉬움 |
| ONNX Runtime INT8 | ~50% 감소 | 2~3x | 1% 미만 | 중간 |

### 5.2 양자화 후 검증

- 양자화 전후 Test set F1-macro 비교 (허용 범위: 1% 이내 하락)
- 추론 속도 벤치마크 (latency per batch)
- 모델 크기 비교 (MB)

---

## 6. 구현 단계

### Step 0: 8만 건 별도 뉴스 데이터 처리 (선행)
- **파일**: `1_data_pipeline/news/gpu/backfill_keywords.ipynb` (기존 재사용)
- 8만 건 CSV/JSONL을 기존 파이프라인(vLLM Qwen + FinBERT)으로 듀얼 추론 실행
- 결과를 `input/extra_news/`에 배치

### Step 1: 데이터 전처리
- **파일**: `prepare_finetune_data.ipynb`
- FinBERT 우선 하이브리드 라벨링 (6-tier 분류)
- 클래스 균형 샘플링 (40:30:30 목표)
- 시간 기반 Train/Valid/Test 분할 -> JSONL 저장

### Step 2: 파인튜닝
- **파일**: `finetune_finbert.ipynb`
- HuggingFace Trainer API 기반
- Gradual Unfreezing 3단계 + Early Stopping + Label Smoothing

### Step 3: 양자화
- **파일**: `quantize_finbert.ipynb`
- Dynamic INT8 양자화 + 성능 비교 리포트

### Step 4: 평가
- **파일**: `evaluate_baseline.py` + `evaluate_finbert.ipynb`
- Test set 평가, 원본 vs 파인튜닝 vs 양자화 비교

### Step 5: 서빙 코드 교체
- **파일**: `1_data_pipeline/news/processors/sentiment_analyzer.py`
- 파인튜닝된 모델 경로 로드 + 양자화 모델 옵션

---

## 7. Acceptance Criteria

| # | 기준 | 측정 방법 |
|---|------|----------|
| AC-1 | Train/Valid/Test 시간 기반 분할, data leakage 없음 | 날짜 범위 겹침 없음 확인 |
| AC-2 | FinBERT 우선 하이브리드 라벨링 적용됨 | Tier별 건수 + 라벨 소스 비율 로그 |
| AC-3 | 클래스 분포 40:30:30 근사 | 분포 통계 출력 |
| AC-4 | 파인튜닝 후 F1-macro가 baseline 대비 >= 5% 향상 | Test set 평가 리포트 |
| AC-5 | Early Stopping 정상 동작 | 학습 로그에서 patience 발동 확인 |
| AC-6 | 양자화 후 F1-macro 하락 1% 이내 | 양자화 전후 비교 리포트 |
| AC-7 | 양자화 모델 크기 50%+ 감소 | 파일 크기 비교 |
| AC-8 | 서빙 코드에서 파인튜닝 모델 정상 로드 및 추론 | `sentiment_analyzer.py` 테스트 |

---

## 8. 리스크 및 완화

| 리스크 | 확률 | 영향 | 완화 방안 |
|--------|------|------|----------|
| 하이브리드 라벨에도 노이즈 잔존 | 중 | 중 | Label Smoothing 0.1, consensus tier 비중 높음, excluded로 노이즈 제거 |
| FinBERT 라벨로 학습하면 자기강화(self-reinforcement) | 중 | 중 | consensus(양쪽 일치)와 qwen_assist(Qwen 보충) tier로 외부 시각 혼합 |
| 하드 샘플만 학습 시 일반 성능 하락 | 중 | 높 | consensus tier가 쉬운 샘플 포함, easy 패턴 유지 |
| NEUTRAL 보충 데이터 품질 | 중 | 낮 | 양쪽 모델 모두 NEUTRAL인 건만 사용 (합의 기반) |
| Catastrophic forgetting | 낮 | 높 | Gradual Unfreezing + 낮은 LR |
| 양자화 후 성능 급락 | 낮 | 중 | Dynamic INT8은 안정적, 문제 시 FP16 서빙 |
| 클래스 균형 강제로 데이터 부족 | 중 | 중 | NEGATIVE 전량 기준 재조정, 최소 수만 건 확보 |

---

## 9. 디렉토리 구조

```
2_news_pipeline/
  FINBERT_FINETUNE_PLAN.md      # 이 계획서
  LABEL_COMPARISON.md           # Claude 100건 검증 결과
  WHY_FINETUNE.md               # 파인튜닝 필요성 문서
  MODEL_BENCHMARK.md            # 모델별 성능 비교표
  prepare_finetune_data.ipynb   # Step 1: 데이터 전처리 & 분할
  finetune_finbert.ipynb        # Step 2: 파인튜닝 학습
  quantize_finbert.ipynb        # Step 3: 양자화
  evaluate_baseline.py          # Step 4: 평가
  input/
    zips/                       # zip 파일 (자동 해제)
    backfill_csv/               # 듀얼 추론 결과 CSV
    hard_samples/               # 하드 샘플 JSONL
    extra_news/                 # 별도 8만건 (선택)
    claude_labeled/              # Claude 100건 라벨 + 비교 스크립트
  data/                         # (gitignored) 전처리된 학습 데이터
    train.jsonl
    valid.jsonl
    test.jsonl
    stats.json
  models/                       # (gitignored) 모델 체크포인트
    finbert-finetuned/
    finbert-quantized/
```