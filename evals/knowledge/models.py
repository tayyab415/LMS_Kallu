"""Logistic baselines and a small causal GRU, all CPU, one thread."""
import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .metrics import row_logloss

torch.set_num_threads(1)


def fit_logistic(X, y, C, max_iter):
    m = make_pipeline(StandardScaler(), LogisticRegression(C=C, max_iter=max_iter))
    return m.fit(X, y)


def predict_logistic(m, X):
    return m.predict_proba(X)[:, 1]


# ---------------------------------------------------------------- GRU

START = 3  # outcome token before the first event


def outcome_token(correct, help_):
    return np.where(help_ == 1, 2, correct).astype(np.int64)


class SkillVocab:
    def __init__(self, skills):
        self.index = {s: i + 2 for i, s in enumerate(sorted(set(skills)))}  # 0 pad, 1 unknown

    def __call__(self, skills):
        return np.array([self.index.get(s, 1) for s in skills], dtype=np.int64)

    def __len__(self):
        return len(self.index) + 2


class KTGRU(torch.nn.Module):
    """P(correct at t) from events < t. history=False removes the recurrent path."""

    def __init__(self, n_skill, emb, hidden, head, history=True):
        super().__init__()
        self.history, self.hidden = history, hidden
        self.skill = torch.nn.Embedding(n_skill, emb, padding_idx=0)
        self.out = torch.nn.Embedding(4, emb)
        self.gru = torch.nn.GRU(2 * emb, hidden, batch_first=True)
        self.head = torch.nn.Sequential(torch.nn.Linear(hidden + emb + 1, head), torch.nn.ReLU(),
                                        torch.nn.Linear(head, 1))

    def forward(self, skill, outcome, item_logit):
        # Shift by one: position t is fed event t-1 (START at t=0).
        B, T = skill.shape
        prev_skill = torch.cat([torch.zeros(B, 1, dtype=skill.dtype), skill[:, :-1]], 1)
        prev_out = torch.cat([torch.full((B, 1), START, dtype=outcome.dtype), outcome[:, :-1]], 1)
        cur = self.skill(skill)
        if self.history:
            h, _ = self.gru(torch.cat([self.skill(prev_skill), self.out(prev_out)], -1))
        else:
            h = torch.zeros(B, T, self.hidden)
        return self.head(torch.cat([h, cur, item_logit.unsqueeze(-1)], -1)).squeeze(-1)


def sequences(d, item_logit, vocab, score_mask=None):
    """Group sorted rows into per-learner tensors. Returns list of dicts."""
    users = d["user"].to_numpy()
    sk = vocab(d["skill"].to_numpy())
    oc = outcome_token(d["correct"].to_numpy(), d["help"].to_numpy())
    y = d["correct"].to_numpy().astype(np.float32)
    il = np.asarray(item_logit, np.float32)
    sm = np.ones(len(d), bool) if score_mask is None else np.asarray(score_mask, bool)
    starts = np.flatnonzero(np.r_[True, users[1:] != users[:-1]])
    ends = np.r_[starts[1:], len(d)]
    return [dict(rows=np.arange(s, e), skill=sk[s:e], out=oc[s:e], y=y[s:e], il=il[s:e], m=sm[s:e])
            for s, e in zip(starts, ends)]


def _batches(seqs, size, rng=None):
    idx = np.argsort([len(s["y"]) for s in seqs], kind="mergesort")
    groups = [idx[i:i + size] for i in range(0, len(idx), size)]
    if rng is not None:
        rng.shuffle(groups)
    for g in groups:
        T = max(len(seqs[i]["y"]) for i in g)
        def pad(key, dtype, fill=0):
            a = np.full((len(g), T), fill, dtype=dtype)
            for j, i in enumerate(g):
                a[j, :len(seqs[i][key])] = seqs[i][key]
            return torch.from_numpy(a)
        yield g, pad("skill", np.int64), pad("out", np.int64), pad("il", np.float32), \
            pad("y", np.float32), pad("m", bool, False)


def predict_gru(model, seqs, n_rows, batch):
    model.eval()
    p = np.full(n_rows, np.nan)
    with torch.no_grad():
        for g, sk, oc, il, _, _ in _batches(seqs, batch):
            prob = torch.sigmoid(model(sk, oc, il)).numpy()
            for j, i in enumerate(g):
                p[seqs[i]["rows"]] = prob[j, :len(seqs[i]["rows"])]
    return p


def train_gru(fit_seqs, n_skill, cfg, hidden, lr, history, epochs=None, val=None):
    """Train; with val=(seqs, rows, y, mask) use early stopping and report best epoch."""
    torch.manual_seed(cfg["seed"])
    rng = np.random.default_rng(cfg["seed"])
    model = KTGRU(n_skill, cfg["emb"], hidden, cfg["head"], history)
    opt = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=cfg["weight_decay"])
    loss_fn = torch.nn.BCEWithLogitsLoss(reduction="sum")
    max_ep = epochs or cfg["max_epochs"]
    best, best_ep, best_state, bad, curve = np.inf, 0, None, 0, []
    for ep in range(1, max_ep + 1):
        model.train()
        for _, sk, oc, il, y, m in _batches(fit_seqs, cfg["batch_learners"], rng):
            opt.zero_grad()
            logit = model(sk, oc, il)
            loss = loss_fn(logit[m], y[m]) / m.sum().clamp(min=1)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
        if val is None:
            continue
        vseqs, n_rows, vy, vmask = val
        p = predict_gru(model, vseqs, n_rows, cfg["batch_learners"])
        ll = float(row_logloss(vy[vmask], p[vmask]).mean())
        curve.append(ll)
        if ll < best - 1e-6:
            best, best_ep, bad = ll, ep, 0
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        else:
            bad += 1
            if bad >= cfg["patience"]:
                break
    if best_state is not None:
        model.load_state_dict(best_state)
    return model, best_ep, curve
