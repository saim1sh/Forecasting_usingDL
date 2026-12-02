# Project file structure

[← Project overview](./project.md) · [Frontend](./front-end.md) · [API](./API.md)

Keep the current Next.js repository root rather than nesting a separate frontend project. Create the proposed application structure incrementally during implementation. The frontend folders, UI components, API adapter, and CSV tests are implemented. The backend, three executed notebooks, prepared data folders, and local trained artifacts are implemented. Raw data lives in `data/raw/`; normalized upload data lives in `data/processed/`. Raw/processed datasets and model/scaler binaries are gitignored, while notebook outputs and compact metrics/manifest files can be versioned. All project Markdown files belong in `Docs/`.

```text
forecasting_dl/
├── Docs/
│   ├── project.md             # Documentation entry point
│   ├── front-end.md
│   ├── API.md
│   ├── dataset.md
│   ├── model.md
│   ├── evaluation.md
│   ├── structure.md
│   ├── roadmap.md
│   └── README.md              # Setup and development instructions
├── app/
│   ├── layout.js              # Shared root layout: font/theme/header
│   ├── page.js                # / route: three forecasting sections
│   ├── history/page.js        # Dataset and prediction history
│   ├── saved/page.js          # Heart-saved history entries
│   └── globals.css            # Tailwind and shadcn theme tokens
├── components/
│   ├── ui/                    # Primitives sourced from shadcn
│   ├── theme-provider.js
│   ├── site-header.js
│   ├── history/
│   │   └── history-list.js    # Shared history and saved listing
│   └── forecast/
│       ├── forecasting-tool.js # Client state and request coordination
│       ├── dataset-upload.js
│       ├── column-mapping.js
│       ├── historical-data.js # Historical scope, dates, and validation
│       ├── date-field.js      # Direct entry and shadcn date picker
│       ├── forecast-config.js
│       ├── configuration-summary.js
│       ├── forecast-result.js
│       └── forecast-chart.js
├── hooks/
│   └── use-forecast-history.js # React subscription and cross-tab updates
├── lib/
│   ├── api.js                 # Fetch and response/error contracts
│   ├── forecast-history.js   # Bounded browser storage and saved priority
│   ├── forecast-options.js    # Labels; capability API is authoritative
│   └── utils.js               # shadcn cn helper
├── components.json
├── tests/
│   ├── historical-data.test.mjs # Optional dates, crossing, reset, inference
│   ├── forecast-options.test.mjs # Configuration selection/capability fallback
│   ├── forecast-history.test.mjs # Persistence, snapshots, favorites, limits
│   └── dataset.test.mjs       # CSV, aggregation, date, and sample checks
├── .env.example               # Frontend API URL placeholder
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI, CORS, lifespan/model loading
│   │   ├── config.py          # Upload limits, TTL, paths
│   │   ├── errors.py          # Consistent API error envelope
│   │   ├── schemas.py         # Request/response validation
│   │   ├── routes/
│   │   │   ├── datasets.py
│   │   │   └── forecasts.py
│   │   └── services/
│   │       ├── dataset.py     # Parsing, mapping, validation
│   │       ├── preprocessing.py # Shared notebook/API transforms
│   │       ├── inference.py
│   │       └── store.py       # Bounded in-memory TTL cache
│   ├── artifacts/
│   │   ├── manifest.example.json # Schema reference
│   │   └── order_count_daily/v1/
│   │       ├── ann.keras
│   │       ├── lstm.keras
│   │       ├── gru.keras
│   │       ├── scaler.pkl
│   │       ├── manifest.json
│   │       ├── preparation.json # Source audit and dataset lineage
│   │       ├── metrics.json
│   │       └── parity.json
│   ├── tests/                 # Aggregation, inference, API/cache contracts
│   ├── .env.example
│   ├── requirements.txt       # Core API dependencies
│   ├── requirements-dev.txt   # Core plus test dependencies
│   ├── requirements-ml.txt    # Optional TensorFlow/scaler runtime
│   ├── requirements-lock.txt  # Core/test dependency snapshot
│   ├── requirements-training.txt # Notebook and ML dependencies
│   └── requirements-training-lock.txt # Executed training environment
├── notebooks/
│   ├── 01_prepare_olist.ipynb
│   ├── 02_train_compare.ipynb
│   ├── 03_evaluate_export.ipynb
│   ├── workflow.py            # Preparation/training/evaluation helpers
│   └── run_pipeline.py        # Execute notebooks in the project environment
├── data/
│   ├── raw/                   # Original Olist files; gitignored
│   ├── processed/             # Normalized CSV, daily series, audit, fit history, plots
│   └── sample/                # Five-row schema example; too short for prediction
└── public/
```

## Responsibilities

Provide the common shell once in `app/layout.js`; do not duplicate headers/layouts inside feature components. Keep `app/page.js` small. Put client interactions in `forecasting-tool.js` without making the entire layout a client component unnecessarily.

Backend routes handle HTTP concerns; services handle preprocessing and model execution. Notebooks import production preprocessing instead of maintaining separate copied implementations.

Update `.gitignore` during implementation for datasets, runtime uploads, `.venv`, secrets, and generated model binaries. Keep small metadata and reproducible instructions under version control. Follow the starter's JavaScript convention; TypeScript migration is not a requirement of this scope.
