# 모델별 성능 벤치마크

> 평가 기준: Qwen2.5-7B-Instruct pseudo-label (ground truth)
> 평가 스크립트: `evaluate_baseline.py --data_dir <CSV폴더>`
> 평가 데이터: 2025~2026.03.16 뉴스 35,805건

---

## 전체 성능 비교 요약

| # | 모델 | 설명 | Accuracy | F1-macro | F1-weighted | 비고 |
|---|------|------|--------:|--------:|-----------:|------|
| 0 | `snunlp/KR-FinBert-SC` | pretrained baseline | | | | 파인튜닝 전 |
| 1 | | | | | | |
| 2 | | | | | | |
| 3 | | | | | | |

---

## 모델 0: snunlp/KR-FinBert-SC (Baseline)

> 날짜: (실행 후 기입)
> 설명: pretrained 모델, 파인튜닝 전 원본

### 서브셋별 성능

| 서브셋 | 건수 | Accuracy | F1-macro | F1-weighted |
|--------|-----:|--------:|--------:|-----------:|
| 전체 | | | | |
| 하드 샘플만 | | | | |
| 일치(easy) 샘플만 | | | | |
| Qwen 고신뢰 (>=0.85) | | | | |

### Confidence 구간별 성능

| 구간 | 건수 | Accuracy | F1-macro | Agreement |
|------|-----:|--------:|--------:|---------:|
| < 0.5 | | | | |
| 0.5~0.7 | | | | |
| 0.7~0.85 | | | | |
| >= 0.85 | | | | |

### 3-Tier 별 성능

| Tier | 건수 | Accuracy | F1-macro |
|------|-----:|--------:|--------:|
| Gold (불일치+Qwen확신) | | | |
| Silver (일치+FB저신뢰) | | | |
| Bronze (Qwen불확실) | | | |
| Easy (일치+고신뢰) | | | |

### Confusion Matrix

> `baseline_results/confusion_matrix_all.png` 참조

---

## 모델 1: (이름)

> 날짜:
> 설명:
> 학습 데이터:
> 하이퍼파라미터: lr=, epochs=, batch_size=

### 서브셋별 성능

| 서브셋 | 건수 | Accuracy | F1-macro | F1-weighted |
|--------|-----:|--------:|--------:|-----------:|
| 전체 | | | | |
| 하드 샘플만 | | | | |
| 일치(easy) 샘플만 | | | | |
| Qwen 고신뢰 (>=0.85) | | | | |

### Confusion Matrix

> 결과 이미지 경로 기입

### Baseline 대비 변화

| 지표 | Baseline | 이 모델 | 변화 |
|------|--------:|-------:|-----:|
| F1-macro (전체) | | | |
| F1-macro (Qwen 고신뢰) | | | |
| 하드 샘플 Accuracy | | | |

### 메모

-

---

## 모델 2: (이름)

> 날짜:
> 설명:
> 학습 데이터:
> 하이퍼파라미터: lr=, epochs=, batch_size=

### 서브셋별 성능

| 서브셋 | 건수 | Accuracy | F1-macro | F1-weighted |
|--------|-----:|--------:|--------:|-----------:|
| 전체 | | | | |
| 하드 샘플만 | | | | |
| 일치(easy) 샘플만 | | | | |
| Qwen 고신뢰 (>=0.85) | | | | |

### Confusion Matrix

> 결과 이미지 경로 기입

### Baseline 대비 변화

| 지표 | Baseline | 이 모델 | 변화 |
|------|--------:|-------:|-----:|
| F1-macro (전체) | | | |
| F1-macro (Qwen 고신뢰) | | | |
| 하드 샘플 Accuracy | | | |

### 메모

-

---

## 모델 3: (이름)

> 날짜:
> 설명:
> 학습 데이터:
> 하이퍼파라미터: lr=, epochs=, batch_size=

### 서브셋별 성능

| 서브셋 | 건수 | Accuracy | F1-macro | F1-weighted |
|--------|-----:|--------:|--------:|-----------:|
| 전체 | | | | |
| 하드 샘플만 | | | | |
| 일치(easy) 샘플만 | | | | |
| Qwen 고신뢰 (>=0.85) | | | | |

### Confusion Matrix

> 결과 이미지 경로 기입

### Baseline 대비 변화

| 지표 | Baseline | 이 모델 | 변화 |
|------|--------:|-------:|-----:|
| F1-macro (전체) | | | |
| F1-macro (Qwen 고신뢰) | | | |
| 하드 샘플 Accuracy | | | |

### 메모

-
