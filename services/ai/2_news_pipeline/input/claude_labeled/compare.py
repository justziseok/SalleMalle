import csv

rows = list(csv.DictReader(open(r'c:\SSAFY\sallaemallae\dev-ai\services\ai\2_news_pipeline\input\claude_labeled\claude_labels.csv', encoding='utf-8')))
fb = sum(1 for r in rows if r['finbert_label'] == r['claude_label'])
lm = sum(1 for r in rows if r['llm_label'] == r['claude_label'])
fl = sum(1 for r in rows if r['finbert_label'] == r['llm_label'])
a3 = sum(1 for r in rows if r['finbert_label'] == r['llm_label'] == r['claude_label'])

print(f"총 {len(rows)}건")
print(f"Claude vs FinBERT 일치: {fb}/{len(rows)} ({fb}%)")
print(f"Claude vs Qwen 일치:    {lm}/{len(rows)} ({lm}%)")
print(f"FinBERT vs Qwen 일치:   {fl}/{len(rows)} ({fl}%)")
print(f"3자 전부 일치:          {a3}/{len(rows)} ({a3}%)")

df = [r for r in rows if r['finbert_label'] != r['claude_label']]
cq = sum(1 for r in df if r['llm_label'] == r['claude_label'])
print(f"\nClaude != FinBERT: {len(df)}건")
print(f"  이 중 Claude == Qwen: {cq}건")
print(f"  이 중 Claude != 둘다: {len(df)-cq}건")

dl = [r for r in rows if r['llm_label'] != r['claude_label']]
fc = sum(1 for r in dl if r['finbert_label'] == r['claude_label'])
print(f"\nClaude != Qwen: {len(dl)}건")
print(f"  이 중 Claude == FinBERT: {fc}건")
print(f"  이 중 Claude != 둘다: {len(dl)-fc}건")