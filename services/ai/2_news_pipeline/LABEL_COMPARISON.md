# FinBERT vs Qwen vs Claude 감성 라벨 비교

> 샘플: backfill CSV에서 100건 추출 (easy 40건, mismatch 40건, low-conf FinBERT 10건, low-conf Qwen 10건)
> 라벨링 기준: 해당 종목의 주가에 미치는 영향 (POSITIVE / NEGATIVE / NEUTRAL)
> 원본 데이터: `input/claude_labeled/claude_labels.csv`

---

## 1. 전체 일치율

| 비교 | 일치 건수 | 일치율 |
|------|----------|--------|
| **Claude vs FinBERT** | **75/100** | **75%** |
| Claude vs Qwen | 65/100 | 65% |
| FinBERT vs Qwen | 49/100 | 49% |
| 3자 전부 일치 | 45/100 | 45% |

**핵심 발견: Claude는 Qwen(65%)보다 FinBERT(75%)와 더 자주 일치한다.**

---

## 2. 서브셋별 분석

### 2.1 Easy 샘플 (FinBERT-Qwen 일치, 40건)

| 비교 | 일치 |
|------|------|
| Claude == FinBERT == Qwen | 39/40 (97.5%) |
| Claude만 다름 | 1/40 (2.5%) |

FinBERT와 Qwen이 일치하는 경우 Claude도 거의 동의 → **쉬운 기사는 세 모델 모두 정확**

### 2.2 Mismatch 샘플 (FinBERT != Qwen, 40건)

FinBERT와 Qwen이 다를 때 Claude는 누구 편인가?

| Claude 판단 | 건수 | 비율 |
|------------|------|------|
| **Claude == FinBERT** | **23** | **57.5%** |
| Claude == Qwen | 15 | 37.5% |
| Claude != 둘 다 | 2 | 5.0% |

**FinBERT와 Qwen이 의견 충돌할 때, Claude는 FinBERT 편을 약 1.5배 더 많이 든다.**

### 2.3 FinBERT 저신뢰 (confidence < 0.7, 10건)

| Claude 판단 | 건수 |
|------------|------|
| Claude == Qwen | 6 |
| Claude == FinBERT | 2 |
| 3자 일치 | 2 |

FinBERT가 확신 못하는 경우엔 Qwen이 더 나음.

### 2.4 Qwen 저신뢰 (confidence ≈ 0, 10건)

| Claude 판단 | 건수 |
|------------|------|
| Claude == FinBERT | 3 |
| 3자 일치 | 5 |
| Claude != 둘 다 | 2 |

Qwen score가 0인 경우 대부분 NEUTRAL 출력 → 사실상 판단 포기 상태.

---

## 3. 주요 불일치 패턴

### Qwen이 틀린 경향 (Claude != Qwen인 35건 분석)
1. **종목과 무관한 기사를 POSITIVE로 판단**: 삼성전자 기사가 아닌데 삼성전자로 태깅된 경우, Qwen이 기사 자체의 긍정성만 보고 POSITIVE
2. **스포츠/프로모션을 POSITIVE로 오판**: 배구 결과, 타이어 할인행사, 전시회 참가 등을 주가 긍정으로 판단
3. **외교/정치 뉴스를 POSITIVE로 오판**: 바이든 방문, 다보스 포럼 등 직접적 주가 영향이 없는 뉴스

### FinBERT가 틀린 경향 (Claude != FinBERT인 25건 분석)
1. **저신뢰 구간(0.5~0.7)에서 NEUTRAL 편향**: 확신 없으면 무조건 NEUTRAL로 빠짐
2. **체결강도/매도잔량 기사 오판**: 주가 하락 맥락인데 기계적으로 POSITIVE 출력
3. **복합적 맥락 이해 부족**: "매출 최대인데 이익 감소" 같은 뉘앙스를 못 잡음

---

## 4. 결론 및 시사점

### Qwen pseudo-label의 한계
- **Qwen이 FinBERT보다 무조건 낫다는 가정은 성립하지 않는다**
- 특히 종목 관련성 판단, 스포츠/프로모션 필터링에서 Qwen이 취약
- Qwen의 POSITIVE 편향이 존재 (종목과 무관한 중립 기사도 POSITIVE로 분류하는 경향)

### FinBERT의 강점
- 고신뢰 구간(> 0.85)에서는 매우 정확
- 단순 감성 분류(명확한 호재/악재)에서는 Qwen보다 나을 수 있음

### FinBERT의 약점
- 저신뢰 구간에서 NEUTRAL 편향
- 복합적 맥락 이해 부족

### 파인튜닝 전략 변경 (이 분석 결과 반영)

위 분석을 바탕으로 **Qwen 전면 신뢰 -> FinBERT 우선 하이브리드** 전략으로 변경:

1. **Qwen pseudo-label만으로 학습하면 POSITIVE 편향이 전이됨** -> 조건부 라벨 선택
2. **FinBERT 고신뢰(>0.85) 구간은 FinBERT 라벨 사용** -> 정확한 영역 보존
3. **FinBERT 저신뢰 + Qwen 고신뢰 구간만 Qwen 보충** -> Qwen은 보조 역할
4. **클래스 비율 40:30:30 목표** -> 기존 POSITIVE 78% / NEUTRAL 4% 편향 해소
5. **양쪽 저신뢰 건은 완전 제외** -> 노이즈 제거
6. 최종 평가는 반드시 사람이 검증한 테스트셋으로 해야 함

상세 전략: `FINBERT_FINETUNE_PLAN.md` 참조