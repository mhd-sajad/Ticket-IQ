# TicketIQ: support ticket triage

[![CI](https://github.com/mhd-sajad/Ticket-IQ/actions/workflows/ci.yml/badge.svg)](https://github.com/mhd-sajad/Ticket-IQ/actions/workflows/ci.yml)

Paste in a support ticket and TicketIQ predicts its category and urgency, highlights the words behind the
prediction, pulls out order numbers and amounts, and suggests a reply from similar past tickets. When it is
unsure, it sends the ticket to a person.

**[Try the live demo](https://ticket-iq-bay.vercel.app/)** · [API docs](https://ticket-iq-yeek.onrender.com/docs)

The API runs on a free server that sleeps when idle, so the first request can take up to a minute.

## Results

Measured on 2,576 test tickets, with near-duplicates of training tickets removed.

| Task | Accuracy | Macro F1 | Always guessing the largest class |
|---|:---:|:---:|:---:|
| Category (4 classes) | 69.4% | 0.588 | 66.4% accuracy, 0.200 macro F1 |
| Urgency (3 classes) | 54.7% | 0.531 | 41.6% accuracy, 0.196 macro F1 |

What this means:

- **Category accuracy is only 3 points above guessing**, because two thirds of the tickets are Technical. The real
  gain is in macro F1, which counts every class equally.
- **It is good at Technical (F1 0.79) and Billing (0.70), and weak at Customer Service (0.48) and Returns (0.38).**
- **Urgency is a hint, not a decision.**
- **Confidence scores run too high.** Category predictions made with about 80% confidence are right 73% of the time.
- **The data is synthetic**, so expect different results on real tickets.

A linear SVM reached higher accuracy (74.2%) but found only 13% of Returns tickets, so I chose logistic
regression for its better macro F1. All tables, including the five-model comparison, are in
[docs/results.md](docs/results.md).

## How it works

1. The ticket is cleaned and turned into TF-IDF features.
2. Two logistic regression models predict category and urgency. The strongest words are shown as the explanation.
3. The same features find similar tickets among 16,622 training tickets, and the best match suggests a reply.
4. NLTK VADER scores sentiment, and regular expressions extract order IDs, amounts, dates, emails and error codes.
5. If category confidence is below 0.50 or urgency confidence is below 0.45, the ticket goes to the review queue.
6. An admin can retrain the category model on reviewed corrections. The new model goes live only if its macro F1 on
   the validation split has not dropped by more than 0.005.

Two things are simpler than they may look: the topics on the Insights page are five keyword rules, not a trained
topic model, and the Live Stream page replays ten sample tickets.

**Stack:** Python 3.11, FastAPI, scikit-learn, spaCy, NLTK, SQLite, React 19, TypeScript, Vite, Tailwind CSS, Docker.
See [docs/architecture.md](docs/architecture.md) for the design and folder layout.

## Run it

With Docker:

```bash
docker compose up --build
```

The app opens at http://localhost:5173 and the API docs at http://localhost:8000/docs.

Without Docker, start the backend from the repo root (Python 3.11):

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
python -m spacy download en_core_web_sm
PYTHONPATH=backend uvicorn app.main:app --port 8000 --no-proxy-headers
```

and the frontend in a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

## Test it

```bash
pytest backend/tests
```

```bash
cd frontend && npm run lint && npm run build
```

Tests use a temporary database. GitHub Actions runs the same checks on every pull request.

## Settings

All are optional environment variables for the backend.

| Variable | Purpose | If unset |
|---|---|---|
| `ADMIN_TOKEN` | Password for retraining the model | Retraining is refused |
| `ALLOWED_ORIGINS` | Comma-separated sites that may call the API from a browser | The Vercel site and localhost:5173 |
| `TICKETIQ_DB_PATH` | Where to keep the SQLite file | `data/ticketiq.db` |

## License

The code is under the [MIT License](LICENSE). The data, and the models trained on it, come from
[customer-support-tickets](https://huggingface.co/datasets/Tobi-Bueck/customer-support-tickets) by Softoft, which is
licensed [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) (non-commercial use only).
