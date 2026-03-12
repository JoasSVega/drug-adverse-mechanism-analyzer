# 💊 Drug Adverse Mechanism Analyzer

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)](https://fastapi.tiangolo.com/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.28+-red.svg)](https://streamlit.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A computational tool for analyzing drugs and predicting possible mechanisms behind adverse drug reactions using public biomedical databases.

## 🎯 Overview

This system implements a comprehensive drug analysis pipeline:

```
Drug Name → Chemical Structure → Molecular Targets → Biological Pathways → Adverse Events → Mechanistic Explanation
```

### Features

- **Chemical Data Retrieval**: Fetches molecular structure (SMILES), formula, and properties from PubChem
- **Target Identification**: Identifies drug-target interactions from ChEMBL database
- **Protein Function Analysis**: Retrieves protein functional information from UniProt
- **Pathway Mapping**: Maps targets to biological pathways via KEGG
- **Adverse Event Analysis**: Retrieves reported adverse reactions from OpenFDA/FAERS
- **Mechanistic Interpretation**: Generates human-readable explanations linking drug mechanisms to adverse events
- **Network Visualization**: Interactive visualization of drug-target-pathway relationships

## 📊 Data Sources

| Database | Information Retrieved |
|----------|----------------------|
| [PubChem](https://pubchem.ncbi.nlm.nih.gov/) | Chemical structure, SMILES, molecular properties |
| [ChEMBL](https://www.ebi.ac.uk/chembl/) | Drug-target relationships, mechanisms of action |
| [UniProt](https://www.uniprot.org/) | Protein functions, disease associations |
| [KEGG](https://www.kegg.jp/) | Biological pathways |
| [OpenFDA](https://open.fda.gov/) | Adverse drug reactions (FAERS data) |

## 🏗️ Architecture

```
drug-adverse-mechanism-analyzer/
│
├── backend/
│   ├── api/              # FastAPI routes and endpoints
│   │   └── routes.py     # /analyze-drug endpoint
│   ├── services/         # External API service clients
│   │   ├── pubchem_service.py
│   │   ├── chembl_service.py
│   │   ├── uniprot_service.py
│   │   ├── kegg_service.py
│   │   └── sider_service.py
│   ├── pipeline/         # Analysis orchestration
│   │   ├── drug_analyzer.py
│   │   └── summary_generator.py
│   ├── models/           # Pydantic data models
│   │   └── schemas.py
│   └── main.py           # FastAPI application entry point
│
├── frontend/
│   └── app.py            # Streamlit web interface
│
├── tests/                # Unit and integration tests
│   ├── test_services.py
│   ├── test_pipeline.py
│   └── test_api.py
│
├── scripts/
│   └── run.py            # Convenience run script
│
├── docs/                 # Documentation
├── requirements.txt      # Python dependencies
└── README.md
```

## 🚀 Quick Start

### Prerequisites

- Python 3.10 or higher
- pip (Python package manager)

### Installation

1. **Clone the repository**
```bash
git clone https://github.com/JoasSVega/drug-adverse-mechanism-analyzer.git
cd drug-adverse-mechanism-analyzer
```

2. **Create and activate a virtual environment**
```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# macOS/Linux
python3 -m venv .venv
source .venv/bin/activate
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
```

### Running the Application

#### Option 1: Run Both Backend and Frontend (Recommended)
```bash
python scripts/run.py both
```

#### Option 2: Run Separately

**Terminal 1 - Backend:**
```bash
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

**Terminal 2 - Frontend:**
```bash
streamlit run frontend/app.py --server.port 8501
```

### Access the Application

- **Frontend (Streamlit)**: http://localhost:8501
- **Backend API**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs

## 📖 API Usage

### Analyze a Drug

**Endpoint:** `POST /api/v1/analyze-drug`

**Request:**
```json
{
    "drug_name": "ibuprofen"
}
```

**Response:**
```json
{
    "drug": "ibuprofen",
    "smiles": "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O",
    "pubchem_cid": "3672",
    "chembl_id": "CHEMBL521",
    "molecular_formula": "C13H18O2",
    "molecular_weight": 206.28,
    "targets": [
        {
            "target_id": "CHEMBL2007",
            "target_name": "Cyclooxygenase-2",
            "target_type": "SINGLE PROTEIN",
            "organism": "Homo sapiens",
            "uniprot_id": "P35354",
            "action_type": "INHIBITOR"
        }
    ],
    "proteins": [...],
    "pathways": [...],
    "adverse_events": [...],
    "mechanistic_summary": "Ibuprofen inhibits Cyclooxygenase-2...",
    "analysis_status": "complete",
    "errors": []
}
```

### Example with cURL

```bash
curl -X POST "http://localhost:8000/api/v1/analyze-drug" \
     -H "Content-Type: application/json" \
     -d '{"drug_name": "aspirin"}'
```

### Example with Python

```python
import requests

response = requests.post(
    "http://localhost:8000/api/v1/analyze-drug",
    json={"drug_name": "metformin"}
)
result = response.json()
print(result["mechanistic_summary"])
```

## 🧪 Testing

Run the test suite:

```bash
# Run all tests
pytest

# Run with verbose output
pytest -v

# Run specific test file
pytest tests/test_services.py

# Run with coverage
pytest --cov=backend tests/
```

## 📋 Example Drugs for Testing

The following drugs have good data coverage across all sources:

| Drug | Category | Expected Results |
|------|----------|-----------------|
| ibuprofen | NSAID | COX inhibition, GI adverse events |
| aspirin | NSAID | COX inhibition, bleeding risk |
| metformin | Antidiabetic | AMPK activation |
| atorvastatin | Statin | HMG-CoA reductase inhibition |
| omeprazole | PPI | H+/K+ ATPase inhibition |
| sertraline | SSRI | Serotonin reuptake inhibition |
| lisinopril | ACE inhibitor | ACE inhibition |
| metoprolol | Beta blocker | Beta-adrenergic blockade |

## ⚙️ Configuration

### Environment Variables (Optional)

Create a `.env` file in the project root:

```env
# API Configuration
API_HOST=0.0.0.0
API_PORT=8000

# Frontend Configuration  
STREAMLIT_PORT=8501

# Logging
LOG_LEVEL=INFO
```

## 🔧 Development

### Code Formatting

```bash
# Format code with Black
black backend/ frontend/ tests/

# Sort imports
isort backend/ frontend/ tests/

# Type checking
mypy backend/
```

### Adding New Data Sources

1. Create a new service in `backend/services/`
2. Extend `BaseService` for HTTP client functionality
3. Add service to the pipeline in `backend/pipeline/drug_analyzer.py`
4. Update tests accordingly

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- [PubChem](https://pubchem.ncbi.nlm.nih.gov/) for chemical data
- [ChEMBL](https://www.ebi.ac.uk/chembl/) for drug-target data
- [UniProt](https://www.uniprot.org/) for protein information
- [KEGG](https://www.kegg.jp/) for pathway data
- [OpenFDA](https://open.fda.gov/) for adverse event data

## ⚠️ Disclaimer

This tool is intended for **educational and research purposes only**. It should not be used for clinical decision-making or as a substitute for professional medical advice. The information provided by this tool may be incomplete or contain errors.

## 📬 Contact

- **Author**: JoasSVega
- **Repository**: [https://github.com/JoasSVega/drug-adverse-mechanism-analyzer](https://github.com/JoasSVega/drug-adverse-mechanism-analyzer)

---

Made with ❤️ for drug safety research