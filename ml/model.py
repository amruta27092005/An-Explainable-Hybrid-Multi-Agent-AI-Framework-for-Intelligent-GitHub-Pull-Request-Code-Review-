"""ML model: TF-IDF token n-grams + Logistic Regression, trained on REAL bug-fix hunks.
Linear model  =>  exact additive explanation:  contribution of a token = coefficient x tf-idf value."""
import os, re

TOKEN = r"[A-Za-z_][A-Za-z_0-9]*|\d+|==|!=|<=|>=|->|\*\*|//|[^\sA-Za-z_0-9]"
MODEL_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models", "ml_agent.joblib")


def clean(text):
    """drop comments so the model reads code, not prose"""
    out = []
    for line in text.splitlines():
        if line.strip().startswith("#"):
            continue
        out.append(re.sub(r"\s+#.*$", "", line))
    return "\n".join(out)


def make_pipeline(C=1.0):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline
    return Pipeline([
        ("tfidf", TfidfVectorizer(token_pattern=TOKEN, lowercase=False, ngram_range=(1, 2), min_df=2,
                                  sublinear_tf=True, max_features=40000, preprocessor=clean)),
        ("clf", LogisticRegression(C=C, max_iter=3000))])


def fit(texts, labels, C=1.0):
    return make_pipeline(C).fit(texts, labels)


def proba(pipe, texts):
    return pipe.predict_proba(texts)[:, 1]


def explain(pipe, text, k=5):
    """top-k tokens pushing the prediction towards 'buggy' : [(token, contribution)]"""
    vec = pipe.named_steps["tfidf"].transform([text])
    coef = pipe.named_steps["clf"].coef_[0]
    names = pipe.named_steps["tfidf"].get_feature_names_out()
    idx = vec.nonzero()[1]
    contrib = sorted(((float(vec[0, i] * coef[i]), names[i]) for i in idx), reverse=True)
    return [(n, round(c, 3)) for c, n in contrib[:k] if c > 0]


def save(pipe, view, path=MODEL_PATH):
    import joblib
    os.makedirs(os.path.dirname(path), exist_ok=True)
    joblib.dump({"pipe": pipe, "view": view}, path)


def load(path=MODEL_PATH):
    """returns (pipeline, view)  view = 'text' (hunk + context) or 'text_changed' (only changed lines)"""
    import joblib
    b = joblib.load(path)
    return b["pipe"], b["view"]
