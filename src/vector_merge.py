from openai import OpenAI
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

class VectorMerger:
    def __init__(self) -> None:
        try:
            from dotenv import load_dotenv
            _ = load_dotenv()
        except Exception as e:
            print("python-dotenv not installed or ..env not found.")
        self.client = OpenAI()
    
    def __create_embeddings(self, inputs:list[str]) -> list[list[float]]:
        response = self.client.embeddings.create(
            model="text-embedding-3-small",
            input=inputs
        )
        vectors = [e.embedding for e in response.data]
        return vectors

    def __embeddings_to_matrix(self, embeddigns:list[list[float]]):
        return np.array(embeddigns)

    def __clustering(self, embeddings, threshold=0.95):
        """Returns a list of clusters, where each cluster is a list of indices.
        The first index in each sub-list is the Representative.

        Args:
            embeddings N x D numpy Array: The embeddings must be normalized, N number of embeddings, D embedding dimension
            threshold (float, optional): The threshold to determine . Defaults to 0.95 (very conservative).
        """

        n_rows = embeddings.shape[0]

        clusters = []
        cluster_leaders = []

        for i in range(n_rows):
            current_vec = embeddings[i]

            matched = False

            if cluster_leaders:
                leaders_matrix = np.array(cluster_leaders)
                sims = np.dot(leaders_matrix, current_vec)

                best_match_idx = np.argmax(sims)
                best_sim = sims[best_match_idx]

                if best_sim >= threshold:
                    clusters[best_match_idx].append(i)
                    matched = True
            
            if not matched:
                clusters.append([i])
                cluster_leaders.append(current_vec)
        
        return clusters
    
    def merge(self, input:list[str], threshold:float) -> list[str]:
        """Merges semantically similar statements

        Args:
            input (list[str]): list of statements to merge
            threshold (float): similarity; between [0,1] (technically cosine similarity score)

        Returns:
            list[str]: the merged statements
        """
        embeddings = self.__create_embeddings(input)
        embeddM = self.__embeddings_to_matrix(embeddings)
        clusters = self.__clustering(embeddM)

        merged = []
        for cluster in clusters:
            leader = cluster[0]
            merged.append(input[leader])
        return merged