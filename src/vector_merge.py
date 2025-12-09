import openai as _openAi
import numpy as _np
import sentence_transformers as _st
import torch as _t
import logging as _logging
from sklearn.preprocessing import normalize as _normalize

class VectorMerger:
    def __init__(self) -> None:
        try:
            from dotenv import load_dotenv
            _ = load_dotenv()
        except Exception as e:
            print("python-dotenv not installed or .env not found.")
        
        self.client = _openAi.OpenAI()
        
        # Initialize Hardware Acceleration for Cross Encoder
        self.device = "cuda" if _t.cuda.is_available() else "mps" if _t.backends.mps.is_available() else "cpu"
        _logging.info(f"VectorMerger initialized on device: {self.device}")
        
        # Load the "Logic Checker" model
        # stsb-roberta-base is excellent at detecting semantic contradiction
        self.cross_encoder = _st.CrossEncoder('cross-encoder/stsb-roberta-base', device=self.device)
    
    def __create_rough_embeddings(self, inputs: list[str]) -> list[list[float]]:
        # Using text-embedding-3-large as requested
        response = self.client.embeddings.create(
            model="text-embedding-3-large",
            input=inputs
        )
        vectors = [e.embedding for e in response.data]
        return vectors

    def __embeddings_to_matrix(self, embeddings: list[list[float]]) -> _np.ndarray:
        # Crucial: Normalize embeddings so Dot Product == Cosine Similarity
        matrix = _np.array(embeddings)
        return _normalize(matrix, axis=1, norm='l2')

    def __cross_check(self, text_a: str, text_b: str, threshold: float) -> bool:
        """
        Returns True if the two texts are logically consistent synonyms.
        """
        # CrossEncoder expects a list of pairs
        score = self.cross_encoder.predict([(text_a, text_b)])[0]
        return score >= threshold

    def __clustering(self, embeddings: _np.ndarray, texts: list[str], threshold: float = 0.95, logic_threshold: float = 0.5):
        """
        Advanced Clustering:
        1. Filter: Find all clusters with high Cosine Similarity.
        2. Verify: Check the top candidates with CrossEncoder to ensure logic/negation holds.
        """
        n_rows = embeddings.shape[0]

        # Clusters stores indices: [[0, 1], [2], [3, 4]]
        clusters = []
        cluster_leaders_vecs = []
        cluster_leaders_indices = []

        for i in range(n_rows):
            current_vec = embeddings[i]
            current_text = texts[i]
            
            matched = False

            if cluster_leaders_vecs:
                # 1. Vectorized Operation: Compare against ALL leaders at once
                leaders_matrix = _np.array(cluster_leaders_vecs)
                sims = _np.dot(leaders_matrix, current_vec)
                
                # 2. Find all potential candidates above threshold
                # returns tuple (array([idx1, idx2]),)
                candidate_indices = _np.where(sims >= threshold)[0]
                
                if len(candidate_indices) > 0:
                    # Sort candidates by similarity (highest/best first)
                    # candidate_indices is an array of indices into 'clusters'
                    sorted_candidates = candidate_indices[_np.argsort(sims[candidate_indices])[::-1]]

                    # 3. Iterate through candidates and verify LOGIC
                    for cluster_idx in sorted_candidates:
                        leader_original_idx = cluster_leaders_indices[cluster_idx]
                        leader_text = texts[leader_original_idx]
                        
                        # --- THE LOGIC GATE ---
                        # "Are 'Car is red' and 'Car is not red' actually the same?"
                        if self.__cross_check(leader_text, current_text, logic_threshold):
                            clusters[cluster_idx].append(i)
                            matched = True
                            break # Found a valid home, stop searching
            
            if not matched:
                # Create new cluster
                clusters.append([i])
                cluster_leaders_vecs.append(current_vec)
                cluster_leaders_indices.append(i)
        
        return clusters

    def merge(self, input: list[str], threshold: float = 0.90, logic_threshold: float = 0.5) -> list[str]:
        """Merges semantically similar statements using a 2-stage (Bi-Encoder + Cross-Encoder) approach.

        Args:
            input (list[str]): list of statements to merge
            threshold (float): Cosine similarity threshold (Fast Pass). Lowered to 0.90 to catch synonyms.
            logic_threshold (float): Logic consistency threshold (Slow Pass). 0.25 is usually good for stsb-roberta.

        Returns:
            list[str]: the merged statements (representatives)
        """
        if not input:
            return []

        embeddings = self.__create_rough_embeddings(input)
        embeddM = self.__embeddings_to_matrix(embeddings)
        
        # Pass texts to clustering for the verification step
        clusters = self.__clustering(embeddM, input, threshold, logic_threshold)

        merged = []
        for cluster in clusters:
            # The representative is the first item in the cluster
            leader_idx = cluster[0]
            merged.append(input[leader_idx])
            
        return merged