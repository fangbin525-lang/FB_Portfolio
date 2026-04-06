# embedding/embedding_client.py
# 方案三：国内ModelScope镜像 | 无代理 | 无API | 开源作品集专用
from sentence_transformers import SentenceTransformer
import tiktoken
from modelscope import snapshot_download

# ===================== 核心配置：国内镜像下载模型 =====================
# 从阿里ModelScope国内服务器下载，秒速，不翻墙、不报错
# 开源项目首选，所有人克隆都能一键运行
model_dir = snapshot_download("damo/nlp_corom_sentence-embedding_english-base")
model = SentenceTransformer(model_dir)

# 文本分块最大Token限制（防止超长文本报错）
MAX_TOKENS = 2048
encoder = tiktoken.get_encoding("cl100k_base")

class DoubaoEmbeddingClient:
    # 批量生成向量（接口兼容原有脚本，不用改主程序）
    def generate_embeddings(self, texts):
        processed_texts = [self._check_text_length(text) for text in texts]
        embeddings = model.encode(processed_texts, convert_to_numpy=True).tolist()
        return embeddings

    # 自动截断超长文本
    def _check_text_length(self, text):
        tokens = encoder.encode(text)
        if len(tokens) > MAX_TOKENS:
            return encoder.decode(tokens[:MAX_TOKENS])
        return text

# 本地测试（单独运行此文件可验证是否正常）
if __name__ == "__main__":
    client = DoubaoEmbeddingClient()
    test_embedding = client.generate_embeddings(["测试文本"])
    print(f"✅ 国内镜像模型加载成功！向量长度：{len(test_embedding[0])}")