from pathlib import Path
import pandas as pd, torch
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.pipeline import make_pipeline
from transformers import AutoTokenizer, AutoModelForSequenceClassification

here = Path(__file__).parent
train = pd.read_csv(here / "data/train.csv")
test = pd.read_csv(here / "data/test.csv")

print("BASELINE: TF-IDF + logistic regression")
base = make_pipeline(TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5)),
                     LogisticRegression(C=10, max_iter=2000))
base.fit(train.text, train.intent)
print(classification_report(test.intent, base.predict(test.text), zero_division=0))

torch.manual_seed(42)
NAME = "distilbert-base-multilingual-cased"
labels = sorted(train.intent.unique())
ids = {l: i for i, l in enumerate(labels)}
device = "cuda" if torch.cuda.is_available() else "cpu"
tok = AutoTokenizer.from_pretrained(NAME)
model = AutoModelForSequenceClassification.from_pretrained(
    NAME, num_labels=len(labels), id2label=dict(enumerate(labels)), label2id=ids).to(device)
opt = torch.optim.AdamW(model.parameters(), lr=3e-5)

model.train()
for epoch in range(8):
    data = train.sample(frac=1, random_state=epoch)
    total = 0
    for i in range(0, len(data), 16):
        batch = data.iloc[i:i + 16]
        x = tok(list(batch.text), padding=True, truncation=True, max_length=64, return_tensors="pt").to(device)
        y = torch.tensor([ids[l] for l in batch.intent], device=device)
        loss = model(**x, labels=y).loss
        loss.backward(); opt.step(); opt.zero_grad()
        total += loss.item()
    print("epoch", epoch + 1, "loss", round(total, 3))

model.eval()
with torch.no_grad():
    x = tok(list(test.text), padding=True, truncation=True, max_length=64, return_tensors="pt").to(device)
    pred = [labels[i] for i in model(**x).logits.argmax(1).tolist()]
print("TRANSFORMER")
print(classification_report(test.intent, pred, zero_division=0))
model.save_pretrained(here / "model"); tok.save_pretrained(here / "model")
