# auto_vector_pipeline.py 【最终版：路径兜底+批量读取jsonl+适配你的结构】
import sys
import os
# 🔴 强制添加项目根目录到Python导入路径，彻底解决模块找不到问题
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# 导入模块（现在100%能找到）
from embedding.embedding_client import DoubaoEmbeddingClient
from vector_db.db_operator import VectorDBOperator
import json

# ====================== 已适配你的路径，无需修改 ======================
INPUT_FOLDER = "./output"
# ==================================================================

# 读取单个jsonl文件
def read_single_jsonl(file_path):
    texts = []
    metadatas = []
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            texts.append(item["content"])
            # 给元数据加上来源文件名，方便后续检索
            meta = item.get("metadata", {})
            meta["source_file"] = os.path.basename(file_path)
            metadatas.append(meta)
    return texts, metadatas

# 扫描文件夹，批量读取所有jsonl
def load_all_preprocessed_files(folder_path):
    all_texts = []
    all_metadatas = []
    # 遍历文件夹所有文件
    for filename in os.listdir(folder_path):
        if filename.endswith(".jsonl"):
            file_path = os.path.join(folder_path, filename)
            print(f"📄 正在读取：{filename}")
            texts, metadatas = read_single_jsonl(file_path)
            all_texts.extend(texts)
            all_metadatas.extend(metadatas)
    return all_texts, all_metadatas

# 全流程自动化
def auto_run():
    print("🔍 开始扫描 output 文件夹所有预处理文件...")
    texts, metadatas = load_all_preprocessed_files(INPUT_FOLDER)
    
    if not texts:
        print("❌ 未找到任何预处理文本文件！")
        return

    print(f"✅ 总计加载 {len(texts)} 条分块文本")
    ids = [f"kb_{i}" for i in range(len(texts))]

    print("🔹 生成向量中...")
    embed_client = DoubaoEmbeddingClient()
    embeddings = embed_client.generate_embeddings(texts)

    print("🔹 写入向量库中...")
    db = VectorDBOperator(db_type="base")
    db.init_collection()
    db.insert_vectors(ids=ids, documents=texts, metadatas=metadatas, embeddings=embeddings)

    print("🎉 【全部完成】所有预处理文件已批量入库！")

if __name__ == "__main__":
    auto_run()