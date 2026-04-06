# test_kb_retrieval.py 知识库检索测试脚本
from vector_db.db_operator import VectorDBOperator
from embedding.embedding_client import DoubaoEmbeddingClient

# 初始化向量库和Embedding
db = VectorDBOperator(db_type="base")
db.init_collection()
embed_client = DoubaoEmbeddingClient()

# 🔍 可自定义检索问题，改成你想查的内容
query = "大语言模型的幻觉问题如何解决？"
print(f"🔍 检索问题：{query}\n")

# 生成问题向量，检索Top3最相关的论文分块
query_embedding = embed_client.generate_embeddings([query])
results = db.search_vectors(query_embedding, top_k=3)

# 格式化打印检索结果
print("📚 检索到的最相关论文分块：")
for i, (doc, meta) in enumerate(zip(results["documents"][0], results["metadatas"][0]), 1):
    print(f"\n=== 第{i}条结果 ===")
    print(f"📄 论文标题：{meta.get('title', '无标题')}")
    print(f"📂 来源分类：{meta.get('category', '无分类')}")
    print(f"🔍 相关内容片段：{doc[:300]}...")  # 仅展示前300字，避免刷屏