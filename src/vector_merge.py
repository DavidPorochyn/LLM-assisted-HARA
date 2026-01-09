from openai import OpenAI as _OpenAi
import numpy as _np
from src.aisuite_client import AiSuiteClient as _AiSuiteClient
from src.config.prompts import VECTOR_MERGE_SYSTEM_PROMPT
from src.config.JSON_schemas import VectorMergeOutput
import json as _json
import queue as _q
import threading as _t

class VectorMerger:
    def __init__(self, model) -> None:
        try:
            from dotenv import load_dotenv
            _ = load_dotenv()
        except Exception as e:
            print("python-dotenv not installed or ..env not found.")
        self.embedd_client = _OpenAi()
        self.client = _AiSuiteClient()
        self.model = model
    
    def __create_embeddings(self, inputs:list[str]) -> list[list[float]]:
        response = self.embedd_client.embeddings.create(
            model="text-embedding-3-small",
            input=inputs
        )
        vectors = [e.embedding for e in response.data]
        return vectors

    def __embeddings_to_matrix(self, embeddigns:list[list[float]]):
        return _np.array(embeddigns)

    def __clustering(self, embeddings, threshold=0.95) -> list[list[int]]:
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
                leaders_matrix = _np.array(cluster_leaders)
                sims = _np.dot(leaders_matrix, current_vec)

                best_match_idx = _np.argmax(sims)
                best_sim = sims[best_match_idx]

                if best_sim >= threshold:
                    clusters[best_match_idx].append(i)
                    matched = True
            
            if not matched:
                clusters.append([i])
                cluster_leaders.append(current_vec)
        
        return clusters
    
    def __merge_similar(self, cluster:list[str], queue:_q.Queue):
        try:
            prompt = "[\"" + "\",\"".join(cluster) + "\"]"
            res = self.client.generate_response_json(prompt, self.model, 1, VECTOR_MERGE_SYSTEM_PROMPT, VectorMergeOutput)
            res = _json.loads(res)
            queue.put(list(res["merged_vectors"]))
        except (_json.JSONDecodeError, Exception) as e:
            queue.put([cluster])
    
    def __find_indices(self, input:list[str], clusters:list[list[str]]) -> list[list[int]]:
        str_to_index = {}
        for i, s in enumerate(input):
            str_to_index[s] = i

        normalized_to_index = {}
        for i, s in enumerate(input):
            normalized_to_index[s.lower().strip()] = i

        index_clusters = []
        i = 0
        for c in clusters:
            index_clusters.append([])
            for s in c:
                if s in str_to_index:
                    index_clusters[i].append(str_to_index[s])
                else:
                    normalized_s = s.lower().strip()
                    matched_idx = None

                    if normalized_s in normalized_to_index:
                        matched_idx = normalized_to_index[normalized_s]
                    else:
                        for orig, idx in normalized_to_index.items():
                            if normalized_s in orig or orig in normalized_s:
                                matched_idx = idx
                                break

                    if matched_idx is not None:
                        index_clusters[i].append(matched_idx)
            i += 1

        index_clusters = [c for c in index_clusters if c]

        return index_clusters
    
    def cluster(self, input:list[str], threshold:float=0.85) -> list[list[int]]:
        """Clusters semantically similar statements

        Args:
            input (list[str]): list of statements to merge
            threshold (float): similarity; between [0,1] (technically cosine similarity score)

        Returns:
            list[list[int]]: the clustered statements (indices)
        """
        embeddings = self.__create_embeddings(input)
        embeddM = self.__embeddings_to_matrix(embeddings)
        clusters = self.__clustering(embeddM, threshold)

        threads = []
        reduced_clusters = _q.Queue()
        for cluster in clusters:
            # only one element in the cluster. Nothing to check
            if len(cluster) == 1:
                reduced_clusters.put([[input[cluster[0]]]])
                continue

            similar = [input[i] for i in cluster]
            t = _t.Thread(target=self.__merge_similar, args=(similar, reduced_clusters))
            t.start()
            threads.append(t)
        
        for t in threads:
            t.join()
        
        clusters = []
        while not reduced_clusters.empty():
            clusters.extend(reduced_clusters.get())
        
        return self.__find_indices(input, clusters)

    def merge(self, input:list[str], threshold:float=0.85) -> list[str]:
        """Merges semantically similar statements

        Args:
             input (list[str]): list of statements to merge
            threshold (float): similarity; between [0,1] (technically cosine similarity score)

        Returns:
            list[str]: The merged statements
        """

        cluster = self.cluster(input, threshold)

        merged = []
        
        for c in cluster:
            i = c[0]
            merged.append(input[i])
        
        return merged

