# FinBERT 파인튜닝 필요성

> 평가 데이터: 2025~2026.03.16 뉴스 35,805건 (backfill 듀얼 추론 결과)

---

## 1. 왜 파인튜닝이 필요한가?

### 1.1 핵심 문제

현재 `snunlp/KR-FinBert-SC`는 한국어 금융 뉴스 감성 분류에서 Qwen2.5-7B 대비 상당한 성능 격차를 보인다.

| 항목 | 수치 |
|------|------|
| 전체 기사 | 35,805건 |
| 하드 샘플 (불일치 또는 저신뢰) | 21,987건 (**61.4%**) |
| 라벨 불일치 (FinBERT != Qwen) | 17,622건 |
| FinBERT 저신뢰 (confidence < 0.7) | 1,988건 |
| LLM 저신뢰 (confidence < 0.7) | 6,238건 |

**FinBERT가 처리하는 뉴스의 61% 이상에서 Qwen과 판단이 다르거나 스스로 확신하지 못한다.**

### 1.2 왜 Qwen을 직접 서빙하지 않는가?

| | FinBERT (BERT-base) | Qwen2.5-7B |
|---|---|---|
| 모델 크기 | ~440MB | ~14GB |
| 추론 속도 (1건) | ~5ms (CPU) | ~200ms (GPU) |
| GPU 필요 | 불필요 (CPU 서빙 가능) | 필수 (VRAM 14GB+) |
| 서빙 비용 | 낮음 | 높음 |
| 배치 처리 | 수만 건/분 | 수백 건/분 |

**결론**: Qwen의 판단력을 FinBERT에 증류(distillation)하여, 작고 빠른 모델로 높은 정확도를 달성하는 것이 최적.

---

## 2. 현재 모델의 주요 약점

1. **높은 불일치율 (61.4%)**: 전체 뉴스의 절반 이상에서 Qwen과 다른 판단
2. **라벨 편향**: FinBERT와 Qwen의 라벨 분포가 다름
3. **저신뢰 예측**: FinBERT confidence < 0.7인 케이스 존재

---

## 3. 파인튜닝 전략 요약

- **학습 데이터**: 50만 건 하드 샘플에서 3-Tier 품질 필터링 -> ~8만 건 선별 + easy 샘플 ~2만 건 혼합
- **라벨**: Qwen pseudo-label 사용 (knowledge distillation)
- **방법**: Full Fine-tuning + Gradual Unfreezing + Label Smoothing
- **상세 계획**: `FINBERT_FINETUNE_PLAN.md` 참조
- **모델별 성능 비교**: `MODEL_BENCHMARK.md` 참조

---

## 4. 참고

- "정답"은 Qwen2.5-7B-Instruct의 pseudo-label이며, 실제 정답이 아님
- 진짜 성능 측정을 위해서는 수동 라벨링된 Test Set (300~500건)이 필요
- `evaluate_baseline.py`로 모든 모델 동일 기준 평가 가능
