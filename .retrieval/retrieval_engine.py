# ./retrieval/retrieval_engine.py
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from embedding.embedding_client import EmbeddingClient
from vector_db.db_operator import VectorDBOperator
from typing import List, Dict, Optional
import jieba
import numpy as np

class RetrievalEngine:
    def __init__(self, 
                 vector_db_path: str = "./vector_db/base_vectors",
                 similarity_threshold: float = 0.7,
                 top_n: int = 5):
        # 对齐已有组件，无额外依赖
        self.embedding_client = EmbeddingClient()
        self.db_operator = VectorDBOperator(persist_path=vector_db_path)
        self.similarity_threshold = similarity_threshold
        self.top_n = top_n

    # 核心功能1：基础语义检索（必选）
    def semantic_retrieval(self, query: str) -> List[Dict]:
        """基础语义检索，基于向量相似度匹配，过滤低相关内容"""
        # 1. 调用已有Embedding客户端生成query向量，与知识库向量空间完全对齐
        query_vector = self.embedding_client.generate_embedding(text=query)
        if not query_vector:
            return []
        
        # 2. 调用已有向量库接口执行相似度检索
        retrieval_results = self.db_operator.search_vectors(
            query_vector=query_vector,
            top_n=self.top_n,
            threshold=self.similarity_threshold
        )
        return retrieval_results

    # 核心功能2：元数据前置过滤检索（必选）
    def metadata_filtered_retrieval(self, 
                                     query: str,
                                     date_range: Optional[List[str]] = None,
                                     source: Optional[List[str]] = None,
                                     track: Optional[List[str]] = None) -> List[Dict]:
        """元数据前置过滤，支持日期、来源、赛道多维度定向召回"""
        query_vector = self.embedding_client.generate_embedding(text=query)
        if not query_vector:
            return []
        
        # 构建过滤条件，对齐分块绑定的5项核心元数据
        filter_conditions = {}
        if date_range and len(date_range) == 2:
            filter_conditions["date"] = {"$gte": date_range[0], "$lte": date_range[1]}
        if source:
            filter_conditions["source"] = {"$in": source}
        if track:
            filter_conditions["track"] = {"$in": track}
        
        # 调用向量库带过滤的检索接口（需db_operator.py提前实现该能力）
        filtered_results = self.db_operator.search_vectors_with_filter(
            query_vector=query_vector,
            filter_conditions=filter_conditions,
            top_n=self.top_n,
            threshold=self.similarity_threshold
        )
        return filtered_results

    # 核心功能3：关键词+语义混合检索兜底（必选）
    def hybrid_retrieval(self, query: str) -> List[Dict]:
        """双路融合检索，解决纯语义检索漏检问题，保障召回完整性"""
        # 1. 语义检索主路
        semantic_results = self.semantic_retrieval(query)
        semantic_ids = [res["block_id"] for res in semantic_results]

        # 2. 关键词匹配辅路
        query_keywords = set(jieba.lcut_for_search(query))
        all_docs = self.db_operator.get_all_docs()  # 需db_operator.py实现全量文档元数据读取
        keyword_match_results = []
        for doc in all_docs:
            doc_keywords = set(jieba.lcut_for_search(doc["text"]))
            keyword_overlap = len(query_keywords & doc_keywords)
            if keyword_overlap >= 2 and doc["block_id"] not in semantic_ids:
                keyword_match_results.append(doc)
        
        # 3. 双路结果合并
        final_results = semantic_results + keyword_match_results[:self.top_n]
        return final_results

    # 核心功能4：检索结果智能优化（必选）
    def optimize_retrieval_results(self, results: List[Dict]) -> List[Dict]:
        """结果去重、加权排序、语义拼接，保障输入大模型的内容高质量"""
        if not results:
            return []
        
        # 1. 基于block_id去重
        unique_results = list({res["block_id"]: res for res in results}.values())
        
        # 2. 加权排序：相似度权重70% + 日期新鲜度权重30%
        for res in unique_results:
            # 日期分数：越新分数越高，适配资讯类内容时效性要求
            date_score = 0.3 * (int(res["date"].replace("-", "")) / 99999999)
            # 相似度分数
            similarity_score = 0.7 * res.get("similarity", 0)
            res["final_score"] = date_score + similarity_score
        
        # 3. 按最终分数降序排序
        sorted_results = sorted(unique_results, key=lambda x: x["final_score"], reverse=True)
        
        # 4. 上下文语义拼接：同文档相邻分块自动合并，避免上下文断裂
        merged_results = []
        temp_doc = {}
        for res in sorted_results:
            doc_key = f"{res['source']}_{res['title']}"
            if doc_key not in temp_doc:
                temp_doc[doc_key] = res
            else:
                # 同文档内容拼接，保留完整元数据
                temp_doc[doc_key]["text"] += f"\n{res['text']}"
        merged_results = list(temp_doc.values())
        
        return merged_results[:self.top_n]

# 单测入口
if __name__ == "__main__":
    engine = RetrievalEngine()
    test_query = "2026年AI大模型行业发展趋势"
    # 测试混合检索全流程
    raw_results = engine.hybrid_retrieval(test_query)
    optimized_results = engine.optimize_retrieval_results(raw_results)
    print("优化后检索结果：", optimized_results)