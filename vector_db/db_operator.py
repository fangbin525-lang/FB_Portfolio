# vector_db/db_operator.py
import chromadb
from chromadb.utils import embedding_functions
import os

# 向量库持久化路径（严格对齐目录规范）
BASE_PERSIST_DIR = "./vector_db/base_vectors"
INCREMENTAL_PERSIST_DIR = "./vector_db/incremental_vectors"

# 确保目录存在
os.makedirs(BASE_PERSIST_DIR, exist_ok=True)
os.makedirs(INCREMENTAL_PERSIST_DIR, exist_ok=True)

class VectorDBOperator:
    def __init__(self, db_type="base"):
        # 选择基线库/增量库
        persist_dir = BASE_PERSIST_DIR if db_type == "base" else INCREMENTAL_PERSIST_DIR
        # 初始化Chroma（本地持久化，轻量免部署）
        self.client = chromadb.PersistentClient(path=persist_dir)
        self.collection = None

    # 创建/获取向量集合
    def init_collection(self, collection_name="kb_collection"):
        self.collection = self.client.get_or_create_collection(name=collection_name)
        return self.collection

    # 批量插入向量+元数据
    def insert_vectors(self, ids, documents, metadatas=None, embeddings=None):
        self.collection.add(
            ids=ids,
            documents=documents,
            metadatas=metadatas if metadatas else [{}]*len(ids),
            embeddings=embeddings
        )

    # 精准检索
    def search_vectors(self, query_embedding, top_k=5):
        return self.collection.query(
            query_embeddings=query_embedding,
            n_results=top_k
        )

    # 按元数据过滤检索
    def search_with_metadata(self, query_embedding, filter_dict, top_k=5):
        return self.collection.query(
            query_embeddings=query_embedding,
            n_results=top_k,
            where=filter_dict
        )

    # 删除集合/清空数据
    def delete_collection(self, collection_name="kb_collection"):
        self.client.delete_collection(name=collection_name)

# 快速测试（运行本文件可验证）
if __name__ == "__main__":
    db = VectorDBOperator(db_type="base")
    db.init_collection()
    print("✅ 向量库初始化成功！数据已持久化到vector_db目录")