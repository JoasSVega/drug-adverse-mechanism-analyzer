"""
Pharmacological Network Builder.

Builds and visualizes drug-target-pathway-adverse event networks
using NetworkX and PyVis.
"""

import logging
from typing import Dict, Any, List, Optional, Tuple
import tempfile
import os

import networkx as nx

logger = logging.getLogger(__name__)


class PharmacologicalNetworkBuilder:
    """
    Builds pharmacological networks showing relationships between:
    - Drug → Target
    - Target → Protein
    - Protein → Pathway
    - Pathway → Adverse Event
    
    Uses NetworkX for graph construction and PyVis for interactive visualization.
    """
    
    # Node colors by type
    NODE_COLORS = {
        "drug": "#FF6B6B",        # Red
        "target": "#4ECDC4",      # Teal
        "protein": "#45B7D1",     # Blue
        "pathway": "#96CEB4",     # Green
        "adverse_event": "#FFEAA7", # Yellow
        "ppi_protein": "#DDA0DD", # Plum (protein-protein interactions)
        "disease": "#F0A8A0",     # Salmon (disease associations)
    }
    
    # Node sizes by type
    NODE_SIZES = {
        "drug": 40,
        "target": 30,
        "protein": 25,
        "pathway": 28,
        "adverse_event": 22,
        "ppi_protein": 18,
        "disease": 20,
    }
    
    # Node shapes for PyVis
    NODE_SHAPES = {
        "drug": "diamond",
        "target": "dot",
        "protein": "dot",
        "pathway": "square",
        "adverse_event": "triangle",
        "ppi_protein": "dot",
        "disease": "star",
    }
    
    def __init__(self):
        """Initialize the network builder."""
        self.graph = nx.DiGraph()
        self._node_id_counter = 0
    
    def _generate_node_id(self, node_type: str, name: str) -> str:
        """Generate a unique node ID."""
        # Clean the name for use as ID
        clean_name = name.replace(" ", "_").replace("/", "_")[:30]
        return f"{node_type}_{clean_name}"
    
    def build_network(
        self,
        drug_name: str,
        smiles: Optional[str],
        targets: List[Dict[str, Any]],
        proteins: List[Dict[str, Any]],
        pathways: List[Dict[str, Any]],
        adverse_events: List[Dict[str, Any]],
        protein_interactions: Optional[List[Dict[str, Any]]] = None,
        disease_associations: Optional[List[Dict[str, Any]]] = None
    ) -> nx.DiGraph:
        """
        Build a pharmacological network from drug analysis data.
        
        Args:
            drug_name: Name of the drug (central node)
            smiles: SMILES notation
            targets: List of target dictionaries
            proteins: List of protein dictionaries
            pathways: List of pathway dictionaries
            adverse_events: List of adverse event dictionaries
            
        Returns:
            NetworkX directed graph
        """
        logger.info(f"Building network for {drug_name}")
        
        # Reset graph
        self.graph = nx.DiGraph()
        
        # Add drug node (central)
        drug_id = self._generate_node_id("drug", drug_name)
        self.graph.add_node(
            drug_id,
            label=drug_name,
            node_type="drug",
            title=f"Drug: {drug_name}\nSMILES: {smiles or 'N/A'}",
            color=self.NODE_COLORS["drug"],
            size=self.NODE_SIZES["drug"],
            shape=self.NODE_SHAPES["drug"]
        )
        
        # Track target-protein mappings for edge creation
        target_protein_map = {}
        protein_pathway_map = {}
        
        # Add target nodes and edges
        for target in targets[:15]:  # Limit for visualization clarity
            target_name = target.get("target_name", "Unknown Target")
            target_id = self._generate_node_id("target", target_name)
            
            # Determine if predicted
            is_predicted = target.get("source") == "predicted"
            prob = target.get("prediction_probability")
            
            title = f"Target: {target_name}"
            if is_predicted:
                title += f"\n[Predicted: {prob:.0%}]" if prob else "\n[Predicted]"
            title += f"\nType: {target.get('target_type', 'N/A')}"
            title += f"\nAction: {target.get('action_type', 'N/A')}"
            
            self.graph.add_node(
                target_id,
                label=target_name[:25] + "..." if len(target_name) > 25 else target_name,
                node_type="target",
                title=title,
                color=self.NODE_COLORS["target"] if not is_predicted else "#FFA07A",  # Lighter for predicted
                size=self.NODE_SIZES["target"],
                shape=self.NODE_SHAPES["target"],
                borderWidth=3 if is_predicted else 1,
                borderWidthSelected=4
            )
            
            # Edge from drug to target
            edge_label = "inhibits" if target.get("action_type") == "INHIBITOR" else "targets"
            self.graph.add_edge(
                drug_id, target_id,
                label=edge_label,
                title=f"{drug_name} {edge_label} {target_name}",
                color="#666666",
                width=2 if not is_predicted else 1,
                dashes=is_predicted  # Dashed line for predicted
            )
            
            # Map target to its UniProt ID if available
            if target.get("uniprot_id"):
                target_protein_map[target_id] = target.get("uniprot_id")
        
        # Add protein nodes and edges
        for protein in proteins[:12]:
            protein_name = protein.get("protein_name", "Unknown Protein")
            uniprot_id = protein.get("uniprot_id", "Unknown")
            protein_node_id = self._generate_node_id("protein", uniprot_id)
            
            title = f"Protein: {protein_name}\nUniProt: {uniprot_id}"
            if protein.get("function"):
                title += f"\nFunction: {protein.get('function')[:100]}..."
            if protein.get("gene_name"):
                title += f"\nGene: {protein.get('gene_name')}"
            
            self.graph.add_node(
                protein_node_id,
                label=protein.get("gene_name") or protein_name[:20],
                node_type="protein",
                title=title,
                color=self.NODE_COLORS["protein"],
                size=self.NODE_SIZES["protein"],
                shape=self.NODE_SHAPES["protein"]
            )
            
            # Connect targets to their proteins
            for target_id, target_uniprot in target_protein_map.items():
                if target_uniprot == uniprot_id:
                    self.graph.add_edge(
                        target_id, protein_node_id,
                        label="encodes",
                        title=f"Encoded by {protein_name}",
                        color="#888888",
                        width=1
                    )
            
            protein_pathway_map[uniprot_id] = protein_node_id
        
        # Add pathway nodes and edges
        for pathway in pathways[:10]:
            pathway_name = pathway.get("pathway_name", "Unknown Pathway")
            pathway_node_id = self._generate_node_id("pathway", pathway_name)
            
            title = f"Pathway: {pathway_name}"
            title += f"\nID: {pathway.get('pathway_id', 'N/A')}"
            title += f"\nSource: {pathway.get('source', 'KEGG')}"
            if pathway.get("description"):
                title += f"\n{pathway.get('description')[:150]}..."
            
            self.graph.add_node(
                pathway_node_id,
                label=pathway_name[:22] + "..." if len(pathway_name) > 22 else pathway_name,
                node_type="pathway",
                title=title,
                color=self.NODE_COLORS["pathway"],
                size=self.NODE_SIZES["pathway"],
                shape=self.NODE_SHAPES["pathway"]
            )
            
            # Connect proteins to pathways
            # In absence of direct mapping, connect to all proteins
            for uniprot_id, protein_node_id in protein_pathway_map.items():
                if protein_node_id in self.graph.nodes():
                    self.graph.add_edge(
                        protein_node_id, pathway_node_id,
                        label="involved_in",
                        title="Protein involved in pathway",
                        color="#aaaaaa",
                        width=1
                    )
                    break  # Just one connection per pathway for clarity
        
        # Add adverse event nodes and edges
        for event in adverse_events[:12]:
            event_name = event.get("adverse_event", "Unknown Event")
            event_node_id = self._generate_node_id("adverse_event", event_name)
            
            severity = event.get("severity", "Unknown")
            frequency = event.get("frequency", "Unknown")
            
            title = f"Adverse Event: {event_name}"
            title += f"\nSeverity: {severity}"
            title += f"\nFrequency: {frequency}"
            
            # Color based on severity
            if severity == "Severe":
                event_color = "#FF4444"
            elif severity == "Moderate":
                event_color = "#FFA500"
            else:
                event_color = self.NODE_COLORS["adverse_event"]
            
            self.graph.add_node(
                event_node_id,
                label=event_name[:20] + "..." if len(event_name) > 20 else event_name,
                node_type="adverse_event",
                title=title,
                color=event_color,
                size=self.NODE_SIZES["adverse_event"],
                shape=self.NODE_SHAPES["adverse_event"]
            )
            
            # Connect pathways to adverse events
            # Use semantic matching for more meaningful connections
            connected = False
            for pathway_id in [n for n in self.graph.nodes() if self.graph.nodes[n].get("node_type") == "pathway"]:
                pathway_label = self.graph.nodes[pathway_id].get("label", "").lower()
                event_lower = event_name.lower()
                
                # Check for semantic relationship
                if self._pathways_event_related(pathway_label, event_lower):
                    self.graph.add_edge(
                        pathway_id, event_node_id,
                        label="associated_with",
                        title=f"Pathway disruption may cause {event_name}",
                        color="#dd6666",
                        width=1
                    )
                    connected = True
                    break
            
            # If no pathway connection found, connect to drug directly
            if not connected:
                self.graph.add_edge(
                    drug_id, event_node_id,
                    label="may_cause",
                    title=f"{drug_name} may cause {event_name}",
                    color="#dd6666",
                    width=1,
                    dashes=True
                )
        
        logger.info(
            f"Network built: {self.graph.number_of_nodes()} nodes, "
            f"{self.graph.number_of_edges()} edges"
        )
        
        # Add protein-protein interaction nodes (Phase 3)
        if protein_interactions:
            existing_proteins = {
                self.graph.nodes[n].get("label", "").lower()
                for n in self.graph.nodes()
                if self.graph.nodes[n].get("node_type") in ("protein", "target")
            }
            
            for ppi in protein_interactions[:10]:
                prot_a = ppi.get("protein_a", "")
                prot_b = ppi.get("protein_b", "")
                score = ppi.get("combined_score", 0)
                
                if not prot_a or not prot_b:
                    continue
                
                # Add new PPI protein nodes
                for prot_name in [prot_a, prot_b]:
                    if prot_name.lower() not in existing_proteins:
                        ppi_node_id = self._generate_node_id("ppi_protein", prot_name)
                        if ppi_node_id not in self.graph.nodes():
                            self.graph.add_node(
                                ppi_node_id,
                                label=prot_name,
                                node_type="ppi_protein",
                                title=f"Interacting Protein: {prot_name}\nScore: {score}",
                                color=self.NODE_COLORS["ppi_protein"],
                                size=self.NODE_SIZES["ppi_protein"],
                                shape=self.NODE_SHAPES["ppi_protein"]
                            )
                            existing_proteins.add(prot_name.lower())
                
                # Add PPI edge
                node_a = self._generate_node_id("ppi_protein", prot_a)
                node_b = self._generate_node_id("ppi_protein", prot_b)
                # Try to find protein in existing nodes
                for n in self.graph.nodes():
                    label = self.graph.nodes[n].get("label", "").lower()
                    if label == prot_a.lower():
                        node_a = n
                    elif label == prot_b.lower():
                        node_b = n
                
                if node_a in self.graph.nodes() and node_b in self.graph.nodes():
                    edge_width = max(1, score / 300) if score else 1
                    self.graph.add_edge(
                        node_a, node_b,
                        label="interacts_with",
                        title=f"PPI score: {score}",
                        color="#CCA0DD",
                        width=edge_width,
                        dashes=False
                    )
        
        # Add disease association nodes (Phase 3)
        if disease_associations:
            for disease in disease_associations[:8]:
                disease_name = disease.get("disease_name", "Unknown Disease")
                disease_node_id = self._generate_node_id("disease", disease_name)
                
                self.graph.add_node(
                    disease_node_id,
                    label=disease_name[:22] + "..." if len(disease_name) > 22 else disease_name,
                    node_type="disease",
                    title=f"Disease: {disease_name}\nScore: {disease.get('score', 'N/A')}",
                    color=self.NODE_COLORS["disease"],
                    size=self.NODE_SIZES["disease"],
                    shape=self.NODE_SHAPES["disease"]
                )
                
                # Connect disease to associated gene's protein node
                assoc_genes = disease.get("associated_genes", [])
                for gene in assoc_genes:
                    for n in self.graph.nodes():
                        node_data = self.graph.nodes[n]
                        if node_data.get("node_type") in ("protein", "target") and \
                           gene.upper() in (node_data.get("label", "").upper()):
                            self.graph.add_edge(
                                n, disease_node_id,
                                label="associated_with",
                                title=f"{gene} associated with {disease_name}",
                                color="#E0A0A0",
                                width=1
                            )
                            break
        
        return self.graph
    
    def get_network_analytics(self) -> Dict[str, Any]:
        """
        Compute network centrality and analytics.
        
        Returns:
            Dictionary with centrality measures and key nodes
        """
        if not self.graph or self.graph.number_of_nodes() == 0:
            return {"centrality": {}, "key_nodes": []}
        
        analytics = {}
        
        # Degree centrality
        degree = nx.degree_centrality(self.graph)
        analytics["degree_centrality"] = {
            node: round(score, 4) for node, score in 
            sorted(degree.items(), key=lambda x: x[1], reverse=True)[:10]
        }
        
        # Betweenness centrality
        try:
            betweenness = nx.betweenness_centrality(self.graph)
            analytics["betweenness_centrality"] = {
                node: round(score, 4) for node, score in 
                sorted(betweenness.items(), key=lambda x: x[1], reverse=True)[:10]
            }
        except Exception:
            analytics["betweenness_centrality"] = {}
        
        # Key nodes (highest degree)
        key_nodes = []
        for node, deg in sorted(degree.items(), key=lambda x: x[1], reverse=True)[:5]:
            node_data = self.graph.nodes[node]
            key_nodes.append({
                "id": node,
                "label": node_data.get("label", node),
                "type": node_data.get("node_type", "unknown"),
                "degree_centrality": round(deg, 4),
                "betweenness": round(analytics.get("betweenness_centrality", {}).get(node, 0), 4)
            })
        
        analytics["key_nodes"] = key_nodes
        
        return analytics
    
    def _pathways_event_related(self, pathway_name: str, event_name: str) -> bool:
        """Check if a pathway and adverse event are semantically related."""
        # Simple keyword matching for demonstration
        relationships = {
            "arachidonic": ["bleeding", "ulcer", "gastrointestinal", "platelet"],
            "prostaglandin": ["bleeding", "gastrointestinal", "renal", "cardiovascular"],
            "coagulation": ["bleeding", "hemorrhage", "thrombosis", "clot"],
            "inflammation": ["pain", "swelling", "redness", "fever"],
            "serotonin": ["nausea", "headache", "anxiety", "insomnia"],
            "dopamine": ["movement", "parkinson", "nausea"],
            "calcium": ["hypotension", "bradycardia", "edema"],
            "cytochrome": ["liver", "hepatic", "toxicity"],
            "immune": ["infection", "immunosuppression", "allergy"]
        }
        
        for pathway_key, event_keywords in relationships.items():
            if pathway_key in pathway_name:
                for keyword in event_keywords:
                    if keyword in event_name:
                        return True
        return False
    
    def get_network_stats(self) -> Dict[str, Any]:
        """Get statistics about the current network."""
        if not self.graph:
            return {}
        
        node_counts = {}
        for node in self.graph.nodes():
            node_type = self.graph.nodes[node].get("node_type", "unknown")
            node_counts[node_type] = node_counts.get(node_type, 0) + 1
        
        return {
            "total_nodes": self.graph.number_of_nodes(),
            "total_edges": self.graph.number_of_edges(),
            "node_counts": node_counts,
            "density": nx.density(self.graph),
            "is_connected": nx.is_weakly_connected(self.graph) if self.graph.number_of_nodes() > 0 else False
        }
    
    def export_to_pyvis(
        self,
        height: str = "600px",
        width: str = "100%",
        notebook: bool = False
    ) -> str:
        """
        Export the network to an interactive PyVis HTML visualization.
        
        Args:
            height: Height of the visualization
            width: Width of the visualization
            notebook: Whether to format for Jupyter notebook
            
        Returns:
            HTML string with the interactive visualization
        """
        try:
            from pyvis.network import Network
        except ImportError:
            logger.warning("PyVis not installed, using fallback HTML")
            return self._generate_fallback_html()
        
        # Create PyVis network
        net = Network(
            height=height,
            width=width,
            directed=True,
            notebook=notebook,
            bgcolor="#ffffff",
            font_color="#333333"
        )
        
        # Configure physics
        net.set_options("""
        {
            "physics": {
                "enabled": true,
                "barnesHut": {
                    "gravitationalConstant": -3000,
                    "centralGravity": 0.3,
                    "springLength": 150,
                    "springConstant": 0.05,
                    "damping": 0.09
                },
                "stabilization": {
                    "enabled": true,
                    "iterations": 100
                }
            },
            "interaction": {
                "hover": true,
                "tooltipDelay": 200,
                "navigationButtons": true,
                "keyboard": true
            },
            "nodes": {
                "font": {
                    "size": 12,
                    "face": "Arial"
                },
                "borderWidth": 2
            },
            "edges": {
                "smooth": {
                    "type": "curvedCW",
                    "forceDirection": "none"
                },
                "arrows": {
                    "to": {
                        "enabled": true,
                        "scaleFactor": 0.5
                    }
                }
            }
        }
        """)
        
        # Add nodes from NetworkX graph
        for node_id in self.graph.nodes():
            node_data = self.graph.nodes[node_id]
            net.add_node(
                node_id,
                label=node_data.get("label", node_id),
                title=node_data.get("title", ""),
                color=node_data.get("color", "#97c2fc"),
                size=node_data.get("size", 20),
                shape=node_data.get("shape", "dot"),
                borderWidth=node_data.get("borderWidth", 1)
            )
        
        # Add edges from NetworkX graph
        for source, target in self.graph.edges():
            edge_data = self.graph.edges[source, target]
            net.add_edge(
                source, target,
                title=edge_data.get("title", ""),
                color=edge_data.get("color", "#666666"),
                width=edge_data.get("width", 1),
                dashes=edge_data.get("dashes", False)
            )
        
        # Generate HTML
        try:
            # Create temp file and read content
            with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False) as f:
                temp_path = f.name
            
            net.save_graph(temp_path)
            
            with open(temp_path, 'r', encoding='utf-8') as f:
                html_content = f.read()
            
            # Clean up temp file
            os.unlink(temp_path)
            
            return html_content
            
        except Exception as e:
            logger.error(f"Failed to generate PyVis HTML: {e}")
            return self._generate_fallback_html()
    
    def _generate_fallback_html(self) -> str:
        """Generate a simple fallback HTML visualization without PyVis."""
        stats = self.get_network_stats()
        
        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Pharmacological Network</title>
            <style>
                body {{ font-family: Arial, sans-serif; padding: 20px; }}
                .stats {{ background: #f5f5f5; padding: 15px; border-radius: 5px; }}
                .legend {{ margin-top: 20px; }}
                .legend-item {{ display: inline-block; margin-right: 20px; }}
                .color-box {{ width: 20px; height: 20px; display: inline-block; margin-right: 5px; vertical-align: middle; }}
            </style>
        </head>
        <body>
            <h2>Pharmacological Network Statistics</h2>
            <div class="stats">
                <p><strong>Total Nodes:</strong> {stats.get('total_nodes', 0)}</p>
                <p><strong>Total Edges:</strong> {stats.get('total_edges', 0)}</p>
                <p><strong>Network Density:</strong> {stats.get('density', 0):.4f}</p>
                <h4>Node Counts by Type:</h4>
                <ul>
        """
        
        for node_type, count in stats.get('node_counts', {}).items():
            color = self.NODE_COLORS.get(node_type, '#cccccc')
            html += f'<li><span class="color-box" style="background:{color}"></span>{node_type}: {count}</li>'
        
        html += """
                </ul>
            </div>
            <div class="legend">
                <h4>Legend:</h4>
        """
        
        for node_type, color in self.NODE_COLORS.items():
            html += f'<span class="legend-item"><span class="color-box" style="background:{color}"></span>{node_type.replace("_", " ").title()}</span>'
        
        html += """
            </div>
            <p><em>Note: Install PyVis for interactive visualization: pip install pyvis</em></p>
        </body>
        </html>
        """
        
        return html
    
    def get_nodes_and_edges(self) -> Tuple[List[Dict], List[Dict]]:
        """
        Get network data as lists of nodes and edges.
        
        Returns:
            Tuple of (nodes_list, edges_list)
        """
        nodes = []
        for node_id in self.graph.nodes():
            node_data = self.graph.nodes[node_id]
            nodes.append({
                "id": node_id,
                "label": node_data.get("label", node_id),
                "node_type": node_data.get("node_type", "unknown"),
                "properties": {
                    "color": node_data.get("color"),
                    "title": node_data.get("title"),
                    "size": node_data.get("size")
                }
            })
        
        edges = []
        for source, target in self.graph.edges():
            edge_data = self.graph.edges[source, target]
            edges.append({
                "source": source,
                "target": target,
                "edge_type": edge_data.get("label", "related_to"),
                "weight": edge_data.get("width", 1)
            })
        
        return nodes, edges
