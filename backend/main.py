"""
FastAPI Application Entry Point.

Main application configuration and startup for the
Drug Adverse Mechanism Analyzer API.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import router as api_router, get_analyzer

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    
    Handles startup and shutdown events for the FastAPI application.
    """
    # Startup
    logger.info("Starting Drug Adverse Mechanism Analyzer API")
    yield
    # Shutdown
    logger.info("Shutting down API...")
    analyzer = get_analyzer()
    await analyzer.close()
    logger.info("Shutdown complete")


# Create FastAPI application
app = FastAPI(
    title="Drug Adverse Mechanism Analyzer",
    description="""
    ## Overview
    
    A computational tool for analyzing drugs and predicting possible mechanisms 
    behind adverse drug reactions using public biomedical databases.
    
    ## Features
    
    - **Chemical Data**: Retrieves molecular structure and properties from PubChem
    - **Drug Targets**: Identifies molecular targets from ChEMBL
    - **Protein Functions**: Fetches protein data from UniProt
    - **Pathways**: Maps targets to biological pathways via KEGG
    - **Adverse Events**: Retrieves reported adverse reactions from OpenFDA
    - **Mechanistic Analysis**: Generates interpretable explanations
    
    ## Data Sources
    
    - [PubChem](https://pubchem.ncbi.nlm.nih.gov/)
    - [ChEMBL](https://www.ebi.ac.uk/chembl/)
    - [UniProt](https://www.uniprot.org/)
    - [KEGG](https://www.kegg.jp/)
    - [OpenFDA](https://open.fda.gov/)
    
    ## Usage
    
    Send a POST request to `/analyze-drug` with a drug name to receive
    a comprehensive analysis report.
    """,
    version="1.0.0",
    contact={
        "name": "Drug Adverse Mechanism Analyzer Team",
        "url": "https://github.com/JoasSVega/drug-adverse-mechanism-analyzer"
    },
    license_info={
        "name": "MIT License",
        "url": "https://opensource.org/licenses/MIT"
    },
    lifespan=lifespan
)

# Configure CORS for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(api_router, prefix="/api/v1")

# Root endpoint
@app.get("/", tags=["System"])
async def root():
    """Root endpoint with API information."""
    return {
        "name": "Drug Adverse Mechanism Analyzer API",
        "version": "1.0.0",
        "documentation": "/docs",
        "api_base": "/api/v1",
        "endpoints": {
            "analyze_drug": "/api/v1/analyze-drug",
            "health": "/api/v1/health",
            "examples": "/api/v1/example-drugs"
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
