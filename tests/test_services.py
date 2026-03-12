"""
Unit tests for service clients.

Tests the individual service modules for proper API integration
and data parsing.
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from backend.services.pubchem_service import PubChemService
from backend.services.chembl_service import ChEMBLService
from backend.services.uniprot_service import UniProtService


class TestPubChemService:
    """Tests for PubChem service client."""
    
    @pytest.fixture
    def service(self):
        return PubChemService()
    
    @pytest.mark.asyncio
    async def test_search_by_name_success(self, service):
        """Test successful drug search by name."""
        # Mock response
        mock_response = {
            "IdentifierList": {
                "CID": [3672]
            }
        }
        
        with patch.object(service, 'get', new_callable=AsyncMock) as mock_get:
            mock_get.side_effect = [
                mock_response,  # First call for CID search
                {  # Second call for properties
                    "PropertyTable": {
                        "Properties": [{
                            "CID": 3672,
                            "CanonicalSMILES": "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O",
                            "MolecularFormula": "C13H18O2",
                            "MolecularWeight": 206.28
                        }]
                    }
                }
            ]
            
            result = await service.search_by_name("ibuprofen")
            
            assert result is not None
            assert result["cid"] == "3672"
            assert result["smiles"] == "CC(C)CC1=CC=C(C=C1)C(C)C(=O)O"
    
    @pytest.mark.asyncio
    async def test_search_by_name_not_found(self, service):
        """Test drug search when drug not found."""
        with patch.object(service, 'get', new_callable=AsyncMock) as mock_get:
            mock_get.return_value = None
            
            result = await service.search_by_name("nonexistentdrug123")
            
            assert result is None


class TestChEMBLService:
    """Tests for ChEMBL service client."""
    
    @pytest.fixture
    def service(self):
        return ChEMBLService()
    
    @pytest.mark.asyncio
    async def test_search_molecule_success(self, service):
        """Test successful molecule search."""
        mock_response = {
            "molecules": [{
                "molecule_chembl_id": "CHEMBL521",
                "pref_name": "IBUPROFEN",
                "molecule_type": "Small molecule",
                "max_phase": 4,
                "molecule_properties": {
                    "full_mwt": "206.28"
                },
                "molecule_structures": {
                    "canonical_smiles": "CC(C)Cc1ccc(cc1)C(C)C(=O)O"
                }
            }]
        }
        
        with patch.object(service, 'get', new_callable=AsyncMock) as mock_get:
            mock_get.return_value = mock_response
            
            result = await service.search_molecule("ibuprofen")
            
            assert result is not None
            assert result["chembl_id"] == "CHEMBL521"
            assert result["pref_name"] == "IBUPROFEN"
    
    @pytest.mark.asyncio
    async def test_get_mechanisms(self, service):
        """Test mechanism of action retrieval."""
        mock_response = {
            "mechanisms": [{
                "mechanism_of_action": "Cyclooxygenase inhibitor",
                "target_chembl_id": "CHEMBL2007",
                "target_pref_name": "Cyclooxygenase-2",
                "action_type": "INHIBITOR"
            }]
        }
        
        with patch.object(service, 'get', new_callable=AsyncMock) as mock_get:
            mock_get.return_value = mock_response
            
            result = await service.get_mechanisms("CHEMBL521")
            
            assert len(result) == 1
            assert result[0]["action_type"] == "INHIBITOR"


class TestUniProtService:
    """Tests for UniProt service client."""
    
    @pytest.fixture
    def service(self):
        return UniProtService()
    
    @pytest.mark.asyncio
    async def test_get_protein_success(self, service):
        """Test successful protein retrieval."""
        mock_response = {
            "primaryAccession": "P35354",
            "uniProtkbId": "PGH2_HUMAN",
            "proteinDescription": {
                "recommendedName": {
                    "fullName": {"value": "Prostaglandin G/H synthase 2"},
                    "shortNames": [{"value": "COX-2"}]
                }
            },
            "genes": [{
                "geneName": {"value": "PTGS2"},
                "synonyms": []
            }],
            "comments": [
                {
                    "commentType": "FUNCTION",
                    "texts": [{"value": "Converts arachidonic acid to prostaglandin H2"}]
                }
            ],
            "organism": {"scientificName": "Homo sapiens"},
            "uniProtKBCrossReferences": []
        }
        
        with patch.object(service, 'get', new_callable=AsyncMock) as mock_get:
            mock_get.return_value = mock_response
            
            result = await service.get_protein("P35354")
            
            assert result is not None
            assert result["uniprot_id"] == "P35354"
            assert result["gene_name"] == "PTGS2"
            assert "Prostaglandin" in result["protein_name"]


class TestServiceIntegration:
    """Integration tests for service coordination."""
    
    @pytest.mark.asyncio
    async def test_service_cleanup(self):
        """Test that services properly close their connections."""
        service = PubChemService()
        
        # Make a request to initialize the client
        with patch.object(service, '_request', new_callable=AsyncMock) as mock_request:
            mock_request.return_value = None
            await service.get("/test")
        
        # Close should not raise
        await service.close()


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
