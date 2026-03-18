# 모델별 성능 벤치마크

> 라벨링 전략: FinBERT 우선 하이브리드 (`LABEL_COMPARISON.md` 기반)
> 평가 스크립트: `evaluate_baseline.py`
> 평가 데이터: 시간 기반 Test split (prepare_finetune_data.ipynb 생성)

---

## 전체 성능 비교 요약

| # | 모델 | 설명 | Accuracy | F1-macro | F1-weighted | 비고 |
|---|------|------|--------:|--------:|-----------:|------|
| 0 | `snunlp/KR-FinBert-SC` | pretrained baseline | | | | 파인튜닝 전 |
| 1 | finbert-finetuned | 하이브리드 라벨 파인튜닝 | | | | |
| 2 | finbert-quantized | INT8 양자화 | | | | |

---

## 모델 0: snunlp/KR-FinBert-SC (Baseline)

> 날짜: (실행 후 기입)
> 설명: pretrained 모델, 파인튜닝 전 원본

### 서브셋별 성능

| 서브셋 | 건수 | Accuracy | F1-macro | F1-weighted |
|--------|-----:|--------:|--------:|-----------:|
| 전체 | | | | |
| 하드 샘플만 | | | | |
| 일치(consensus) 샘플만 | | | | |
| FinBERT 고신뢰 (>=0.85) | | | | |

### Confidence 구간별 성능

| 구간 | 건수 | Accuracy | F1-macro | Agreement |
|------|-----:|--------:|--------:|---------:|
| < 0.5 | | | | |
| 0.5~0.7 | | | | |
| 0.7~0.85 | | | | |
| >= 0.85 | | | | |

### Tier별 성능 (하이브리드 기준)

| Tier | 건수 | Accuracy | F1-macro |
|------|-----:|--------:|--------:|
| consensus (양쪽 일치) | | | |
| finbert_high (FB고신뢰) | | | |
| qwen_assist (Qwen보충) | | | |
| finbert_mid (FB중신뢰) | | | |
| neutral_boost (NEUTRAL보충) | | | |

### Confusion Matrix

> `baseline_results/confusion_matrix_all.png` 참조

---

## 모델 1: finbert-finetuned (하이브리드 라벨)

> 날짜:
> 설명: FinBERT 우선 하이브리드 라벨로 파인튜닝
> 학습 데이터: ~N만 건 (POSITIVE 40% / NEGATIVE 30% / NEUTRAL 30%)
> 하이퍼파라미터: Gradual Unfreezing 3단계, label_smoothing=0.1

### 서브셋별 성능

| 서브셋 | 건수 | Accuracy | F1-macro | F1-weighted |
|--------|-----:|--------:|--------:|-----------:|
| 전체 | | | | |
| 하드 샘플만 | | | | |
| consensus 샘플만 | | | | |
| FinBERT 고신뢰 (>=0.85) | | | | |

### Confusion Matrix

> 결과 이미지 경로 기입

### Baseline 대비 변화

| 지표 | Baseline | 이 모델 | 변화 |
|------|--------:|-------:|-----:|
| F1-macro (전체) | | | |
| F1-macro (consensus) | | | |
| 하드 샘플 Accuracy | | | |

### 메모

-

---

## 모델 2: finbert-quantized (INT8)

> 날짜:
> 설명: 모델 1을 Dynamic INT8 양자화
> 모델 크기: MB -> MB (감소율: %)

### 서브셋별 성능

| 서브셋 | 건수 | Accuracy | F1-macro | F1-weighted |
|--------|-----:|--------:|--------:|-----------:|
| 전체 | | | | |
| 하드 샘플만 | | | | |
| consensus 샘플만 | | | | |

### 양자화 전후 비교

| 지표 | FP32 | INT8 | 변화 |
|------|-----:|-----:|-----:|
| F1-macro | | | |
| 모델 크기 (MB) | | | |
| 추론 속도 (ms/batch) | | | |

### 메모

-