"""
FinBERT Baseline 성능 평가 스크립트

현재 snunlp/KR-FinBert-SC 모델의 성능을 Qwen pseudo-label 기준으로 측정한다.
파인튜닝 후 모델과 비교하기 위한 baseline 수치를 확보하는 것이 목적.

사용법:
    python evaluate_baseline.py --data_dir /path/to/csv_folder
    python evaluate_baseline.py --data_dir /path/to/csv_folder --output_dir ./baseline_results
"""

import argparse
import glob
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # GUI 없는 환경 대응
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)


LABEL_ORDER = ["POSITIVE", "NEGATIVE", "NEUTRAL"]


def load_all_csvs(data_dir: str) -> pd.DataFrame:
    """data_dir 내 모든 CSV 파일을 하나의 DataFrame으로 합친다."""
    csv_files = glob.glob(os.path.join(data_dir, "*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"CSV 파일이 없습니다: {data_dir}")

    dfs = []
    for f in csv_files:
        try:
            df = pd.read_csv(f)
            dfs.append(df)
        except Exception as e:
            print(f"  [WARN] {os.path.basename(f)} 로드 실패: {e}")

    combined = pd.concat(dfs, ignore_index=True)
    print(f"CSV 파일 {len(csv_files)}개 로드 완료 -> 총 {len(combined):,}건")
    return combined


def preprocess(df: pd.DataFrame) -> pd.DataFrame:
    """필수 컬럼 확인 및 결측치 제거."""
    required_cols = ["finbert_label", "finbert_score", "llm_label", "llm_score",
                     "is_label_mismatch", "is_low_conf_finbert", "is_low_conf_llm", "is_hard_sample"]
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        raise ValueError(f"필수 컬럼 누락: {missing}")

    before = len(df)
    df = df.dropna(subset=["finbert_label", "llm_label", "finbert_score", "llm_score"])
    after = len(df)
    if before != after:
        print(f"  결측치 제거: {before:,} -> {after:,} ({before - after:,}건 제거)")

    # 라벨 통일 (대문자)
    df["finbert_label"] = df["finbert_label"].str.upper().str.strip()
    df["llm_label"] = df["llm_label"].str.upper().str.strip()

    # 유효 라벨만 필터
    valid_mask = df["finbert_label"].isin(LABEL_ORDER) & df["llm_label"].isin(LABEL_ORDER)
    filtered = df[valid_mask]
    if len(filtered) < len(df):
        print(f"  유효 라벨 필터: {len(df):,} -> {len(filtered):,}")

    return filtered.reset_index(drop=True)


def print_data_overview(df: pd.DataFrame):
    """데이터 기본 통계를 출력한다."""
    total = len(df)
    hard = df["is_hard_sample"].sum()
    easy = total - hard
    mismatch = df["is_label_mismatch"].sum()
    low_conf_fb = df["is_low_conf_finbert"].sum()
    low_conf_llm = df["is_low_conf_llm"].sum()

    print("\n" + "=" * 60)
    print("  데이터 개요")
    print("=" * 60)
    print(f"  전체 기사:       {total:>8,}건")
    print(f"  일치 (easy):     {easy:>8,}건 ({easy/total*100:.1f}%)")
    print(f"  하드 샘플:       {hard:>8,}건 ({hard/total*100:.1f}%)")
    print(f"    - 라벨 불일치: {mismatch:>8,}건")
    print(f"    - FinBERT 저신뢰: {low_conf_fb:>8,}건")
    print(f"    - LLM 저신뢰:    {low_conf_llm:>8,}건")
    print()

    print("  [FinBERT 라벨 분포]")
    for label in LABEL_ORDER:
        cnt = (df["finbert_label"] == label).sum()
        print(f"    {label:>10}: {cnt:>8,}건 ({cnt/total*100:.1f}%)")

    print("\n  [Qwen 라벨 분포]")
    for label in LABEL_ORDER:
        cnt = (df["llm_label"] == label).sum()
        print(f"    {label:>10}: {cnt:>8,}건 ({cnt/total*100:.1f}%)")
    print()


def evaluate_finbert_vs_qwen(df: pd.DataFrame, subset_name: str = "전체"):
    """FinBERT 예측을 Qwen 라벨(pseudo ground truth) 기준으로 평가한다."""
    y_true = df["llm_label"]
    y_pred = df["finbert_label"]

    acc = accuracy_score(y_true, y_pred)
    f1_macro = f1_score(y_true, y_pred, labels=LABEL_ORDER, average="macro", zero_division=0)
    f1_weighted = f1_score(y_true, y_pred, labels=LABEL_ORDER, average="weighted", zero_division=0)

    print(f"\n{'=' * 60}")
    print(f"  FinBERT Baseline 평가 [{subset_name}] (n={len(df):,})")
    print(f"{'=' * 60}")
    print(f"  Accuracy:     {acc:.4f}")
    print(f"  F1-macro:     {f1_macro:.4f}")
    print(f"  F1-weighted:  {f1_weighted:.4f}")
    print()

    # 클래스별 상세 리포트
    report = classification_report(
        y_true, y_pred, labels=LABEL_ORDER, digits=4, zero_division=0
    )
    print(report)

    # Confusion Matrix
    cm = confusion_matrix(y_true, y_pred, labels=LABEL_ORDER)
    print("  Confusion Matrix (행=Qwen정답, 열=FinBERT예측):")
    print(f"  {'':>12} {'POSITIVE':>10} {'NEGATIVE':>10} {'NEUTRAL':>10}")
    for i, label in enumerate(LABEL_ORDER):
        row = "  ".join(f"{v:>10,}" for v in cm[i])
        print(f"  {label:>12} {row}")
    print()

    return {
        "subset": subset_name,
        "n": len(df),
        "accuracy": acc,
        "f1_macro": f1_macro,
        "f1_weighted": f1_weighted,
        "confusion_matrix": cm,
    }


def evaluate_by_confidence_bins(df: pd.DataFrame) -> list[dict]:
    """FinBERT confidence 구간별 성능을 분석한다. 리포트용 데이터도 반환."""
    bins = [(0.0, 0.5), (0.5, 0.7), (0.7, 0.85), (0.85, 1.01)]
    bin_names = ["< 0.5", "0.5~0.7", "0.7~0.85", ">= 0.85"]

    print(f"\n{'=' * 60}")
    print("  FinBERT Confidence 구간별 성능")
    print(f"{'=' * 60}")
    print(f"  {'구간':>12} {'건수':>8} {'Accuracy':>10} {'F1-macro':>10} {'Agreement':>10}")

    bin_results = []
    for (lo, hi), name in zip(bins, bin_names):
        mask = (df["finbert_score"] >= lo) & (df["finbert_score"] < hi)
        subset = df[mask]
        if len(subset) == 0:
            print(f"  {name:>12} {'0':>8} {'-':>10} {'-':>10} {'-':>10}")
            bin_results.append({"name": name, "n": 0, "accuracy": 0, "f1_macro": 0, "agreement": 0})
            continue

        acc = accuracy_score(subset["llm_label"], subset["finbert_label"])
        f1 = f1_score(subset["llm_label"], subset["finbert_label"],
                      labels=LABEL_ORDER, average="macro", zero_division=0)
        agree = (subset["finbert_label"] == subset["llm_label"]).mean()
        print(f"  {name:>12} {len(subset):>8,} {acc:>10.4f} {f1:>10.4f} {agree:>10.4f}")
        bin_results.append({"name": name, "n": len(subset), "accuracy": acc, "f1_macro": f1, "agreement": agree})
    print()
    return bin_results


def evaluate_by_tier(df: pd.DataFrame) -> list[dict]:
    """3-Tier 기준으로 분류하고 각 Tier별 성능을 분석한다. 리포트용 데이터도 반환."""
    # Tier 분류
    gold_mask = (df["is_label_mismatch"] == True) & (df["llm_score"] >= 0.85)
    silver_mask = ((df["is_label_mismatch"] == False) &
                   (df["is_low_conf_finbert"] == True) &
                   (df["llm_score"] >= 0.85))
    bronze_mask = df["llm_score"] < 0.85
    # 나머지 = 일치 + 고신뢰 (easy)
    easy_mask = ~(gold_mask | silver_mask | bronze_mask)

    tiers = [
        ("Gold (불일치+Qwen확신)", gold_mask),
        ("Silver (일치+FB저신뢰)", silver_mask),
        ("Bronze (Qwen불확실)", bronze_mask),
        ("Easy (일치+고신뢰)", easy_mask),
    ]

    print(f"\n{'=' * 60}")
    print("  3-Tier + Easy 별 FinBERT 성능")
    print(f"{'=' * 60}")
    print(f"  {'Tier':>25} {'건수':>8} {'Accuracy':>10} {'F1-macro':>10}")

    tier_results = []
    for name, mask in tiers:
        subset = df[mask]
        if len(subset) == 0:
            print(f"  {name:>25} {'0':>8} {'-':>10} {'-':>10}")
            tier_results.append({"name": name, "n": 0, "accuracy": 0, "f1_macro": 0})
            continue

        acc = accuracy_score(subset["llm_label"], subset["finbert_label"])
        f1 = f1_score(subset["llm_label"], subset["finbert_label"],
                      labels=LABEL_ORDER, average="macro", zero_division=0)
        print(f"  {name:>25} {len(subset):>8,} {acc:>10.4f} {f1:>10.4f}")
        tier_results.append({"name": name, "n": len(subset), "accuracy": acc, "f1_macro": f1})
    print()
    return tier_results


def save_confusion_matrix_plot(cm: np.ndarray, title: str, output_path: str):
    """Confusion Matrix를 히트맵으로 저장한다."""
    fig, ax = plt.subplots(figsize=(8, 6))
    im = ax.imshow(cm, interpolation="nearest", cmap=plt.cm.Blues)
    ax.figure.colorbar(im, ax=ax)

    ax.set(
        xticks=np.arange(len(LABEL_ORDER)),
        yticks=np.arange(len(LABEL_ORDER)),
        xticklabels=LABEL_ORDER,
        yticklabels=LABEL_ORDER,
        title=title,
        ylabel="Qwen Label (pseudo ground truth)",
        xlabel="FinBERT Prediction",
    )
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right")

    # 셀에 숫자 표시
    thresh = cm.max() / 2.0
    for i in range(len(LABEL_ORDER)):
        for j in range(len(LABEL_ORDER)):
            ax.text(j, i, format(cm[i, j], ",d"),
                    ha="center", va="center",
                    color="white" if cm[i, j] > thresh else "black")

    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    print(f"  Confusion Matrix 저장: {output_path}")


def save_results_csv(results: list[dict], output_path: str):
    """평가 결과를 CSV로 저장한다."""
    rows = []
    for r in results:
        rows.append({
            "subset": r["subset"],
            "n": r["n"],
            "accuracy": round(r["accuracy"], 4),
            "f1_macro": round(r["f1_macro"], 4),
            "f1_weighted": round(r["f1_weighted"], 4),
        })
    pd.DataFrame(rows).to_csv(output_path, index=False)
    print(f"  결과 CSV 저장: {output_path}")



def main():
    parser = argparse.ArgumentParser(description="FinBERT Baseline 평가")
    parser.add_argument("--data_dir", type=str, required=True,
                        help="backfill 처리된 CSV 파일들이 있는 폴더 경로")
    parser.add_argument("--output_dir", type=str, default="./baseline_results",
                        help="결과 저장 폴더 (기본: ./baseline_results)")
    parser.add_argument("--high_conf_only", action="store_true",
                        help="Qwen 고신뢰(llm_score >= 0.85) 데이터만 평가")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. 데이터 로드
    df = load_all_csvs(args.data_dir)
    df = preprocess(df)

    # 2. 데이터 개요
    print_data_overview(df)

    results = []

    # 3. 전체 평가
    r_all = evaluate_finbert_vs_qwen(df, "전체")
    results.append(r_all)

    # 4. 하드 샘플만 평가
    hard_df = df[df["is_hard_sample"] == True]
    if len(hard_df) > 0:
        r_hard = evaluate_finbert_vs_qwen(hard_df, "하드 샘플만")
        results.append(r_hard)

    # 5. 일치(easy) 샘플만 평가
    easy_df = df[df["is_hard_sample"] == False]
    if len(easy_df) > 0:
        r_easy = evaluate_finbert_vs_qwen(easy_df, "일치(easy) 샘플만")
        results.append(r_easy)

    # 6. Qwen 고신뢰 데이터만 평가 (더 신뢰할 수 있는 baseline)
    high_conf_df = df[df["llm_score"] >= 0.85]
    if len(high_conf_df) > 0:
        r_hc = evaluate_finbert_vs_qwen(high_conf_df, "Qwen 고신뢰 (>=0.85)")
        results.append(r_hc)

    # 7. Confidence 구간별 분석
    conf_bins_data = evaluate_by_confidence_bins(df)

    # 8. Tier별 분석
    tier_data = evaluate_by_tier(df)

    # 9. 결과 저장
    save_results_csv(results, str(output_dir / "baseline_metrics.csv"))
    save_confusion_matrix_plot(
        r_all["confusion_matrix"],
        "FinBERT Baseline - Confusion Matrix (전체)",
        str(output_dir / "confusion_matrix_all.png"),
    )
    if len(high_conf_df) > 0:
        save_confusion_matrix_plot(
            r_hc["confusion_matrix"],
            "FinBERT Baseline - Confusion Matrix (Qwen 고신뢰)",
            str(output_dir / "confusion_matrix_high_conf.png"),
        )

    # 10. 요약
    print("\n" + "=" * 60)
    print("  BASELINE 요약 (파인튜닝 전 비교용)")
    print("=" * 60)
    for r in results:
        print(f"  [{r['subset']}] Accuracy={r['accuracy']:.4f}, F1-macro={r['f1_macro']:.4f}")
    print(f"\n  결과 저장 위치: {output_dir.resolve()}")
    print("=" * 60)


if __name__ == "__main__":
    main()