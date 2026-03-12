#!/usr/bin/env python
"""
Quick test script to verify the API is working.
Run the backend first, then run this script.
"""

import requests
import json
import sys


def test_api():
    """Test the Drug Adverse Mechanism Analyzer API."""
    base_url = "http://localhost:8000"
    
    print("=" * 60)
    print("Testing Drug Adverse Mechanism Analyzer API")
    print("=" * 60)
    
    # Test 1: Root endpoint
    print("\n[1] Testing root endpoint...")
    try:
        response = requests.get(f"{base_url}/", timeout=10)
        if response.status_code == 200:
            print("✓ Root endpoint working")
            print(f"  Response: {response.json()}")
        else:
            print(f"✗ Root endpoint failed: {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("✗ Could not connect to API. Is the server running?")
        print("  Start the server with: python -m uvicorn backend.main:app --port 8000")
        return False
    
    # Test 2: Health check
    print("\n[2] Testing health endpoint...")
    response = requests.get(f"{base_url}/api/v1/health", timeout=10)
    if response.status_code == 200:
        print("✓ Health check passed")
        print(f"  Response: {response.json()}")
    else:
        print(f"✗ Health check failed: {response.status_code}")
    
    # Test 3: Example drugs
    print("\n[3] Testing example drugs endpoint...")
    response = requests.get(f"{base_url}/api/v1/example-drugs", timeout=10)
    if response.status_code == 200:
        data = response.json()
        print("✓ Example drugs retrieved")
        print(f"  Found {len(data['examples'])} example drugs")
    else:
        print(f"✗ Example drugs failed: {response.status_code}")
    
    # Test 4: Analyze a drug (this may take time)
    print("\n[4] Testing drug analysis endpoint (this may take 30-60 seconds)...")
    drug_name = "aspirin"
    
    try:
        response = requests.post(
            f"{base_url}/api/v1/analyze-drug",
            json={"drug_name": drug_name},
            timeout=120
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"✓ Drug analysis completed for '{drug_name}'")
            print(f"  Status: {result.get('analysis_status')}")
            print(f"  SMILES: {result.get('smiles', 'N/A')[:50]}...")
            print(f"  Targets found: {len(result.get('targets', []))}")
            print(f"  Proteins: {len(result.get('proteins', []))}")
            print(f"  Pathways: {len(result.get('pathways', []))}")
            print(f"  Adverse events: {len(result.get('adverse_events', []))}")
            
            if result.get('errors'):
                print(f"  Warnings: {result['errors']}")
            
            # Save full result to file
            with open("test_result.json", "w") as f:
                json.dump(result, f, indent=2)
            print("  Full result saved to test_result.json")
            
        else:
            print(f"✗ Drug analysis failed: {response.status_code}")
            print(f"  Error: {response.text}")
            return False
            
    except requests.exceptions.Timeout:
        print("✗ Drug analysis timed out")
        return False
    
    print("\n" + "=" * 60)
    print("All tests completed successfully! ✓")
    print("=" * 60)
    
    return True


if __name__ == "__main__":
    success = test_api()
    sys.exit(0 if success else 1)
