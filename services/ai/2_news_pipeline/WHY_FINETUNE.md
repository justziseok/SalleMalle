# FinBERT 파인튜닝 필요성

> 평가 데이터: 2025~2026.03.16 뉴스 35,805건 (backfill 듀얼 추론 결과)
> 라벨 검증: Claude 100건 독립 평가 (`LABEL_COMPARISON.md`)

---

## 1. 왜 파인튜닝이 필요한가?

### 1.1 핵심 문제

현재 `snunlp/KR-FinBert-SC`는 한국어 금융 뉴스 감성 분류에서 상당수 케이스에서 불확실한 판단을 보인다.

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

**결론**: FinBERT의 빠른 속도와 저비용 서빙을 유지하면서, 파인튜닝으로 정확도를 개선하는 것이 최적.

### 1.3 Qwen만 신뢰할 수 없는 이유

Claude 100건 독립 검증 결과 (`LABEL_COMPARISON.md`):

| 비교 | 일치율 |
|------|--------|
| Claude vs FinBERT | **75%** |
| Claude vs Qwen | 65% |
| 불일치 시 Claude == FinBERT | 57.5% |
| 불일치 시 Claude == Qwen | 37.5% |

- **Qwen의 POSITIVE 편향**: 종목과 무관한 기사, 스포츠/프로모션도 POSITIVE로 판단
- **FinBERT의 강점**: 고신뢰 구간(>0.85)에서 매우 정확
- **FinBERT의 약점**: 저신뢰 구간에서 NEUTRAL 편향, 복합적 맥락 이해 부족

---

## 2. 파인튜닝 전략: FinBERT 우선 하이브리드

### 2.1 핵심 원칙

Qwen pseudo-label을 전면 신뢰하지 않고, **FinBERT가 확신하는 영역은 FinBERT 라벨**, **FinBERT가 불확실한 영역만 Qwen으로 보충**하는 하이브리드 접근.

### 2.2 Tier별 라벨 소스

| Tier | 라벨 소스 | 근거 |
|------|----------|------|
| consensus (양쪽 일치) | 합의 라벨 | Claude 97.5% 동의 |
| finbert_high (conf >= 0.85) | FinBERT | 고신뢰 구간 정확 |
| qwen_assist (FB 저신뢰 + Qwen 고신뢰) | Qwen | FinBERT 확신 없을 때 Qwen 보충 |
| finbert_mid (불일치 + FB 중신뢰) | FinBERT | Claude 57.5% 동의 |
| neutral_boost (양쪽 NEUTRAL) | NEUTRAL | 클래스 균형 보충 |
| excluded (양쪽 저신뢰) | 제외 | 노이즈 |

### 2.3 클래스 균형 목표

| 클래스 | 이전 (Qwen 전면 신뢰) | 현재 (하이브리드) |
|--------|---------------------|-----------------|
| POSITIVE | 78% | **40%** |
| NEGATIVE | 18% | **30%** |
| NEUTRAL | 4% | **30%** |

POSITIVE 다운샘플링 + neutral_boost로 NEUTRAL 보충.

---

## 3. 기대 효과

1. **POSITIVE 편향 제거**: Qwen의 POSITIVE 과다 분류가 학습 데이터에 전이되지 않음
2. **NEUTRAL 학습 가능**: 기존 4%에서 30%로 보충, 모델이 NEUTRAL을 제대로 학습
3. **FinBERT 강점 보존**: 고신뢰 구간의 정확한 판단을 self-training으로 강화
4. **노이즈 감소**: 양쪽 저신뢰 건 완전 제외

---

## 4. 참고

- 상세 계획: `FINBERT_FINETUNE_PLAN.md`
- 라벨 비교 분석: `LABEL_COMPARISON.md`
- 모델별 성능 비교: `MODEL_BENCHMARK.md`
- "정답"은 여전히 pseudo-label이며, 최종 성능 측정은 수동 라벨링 Test Set이 필요
- `evaluate_baseline.py`로 모든 모델 동일 기준 평가 가능