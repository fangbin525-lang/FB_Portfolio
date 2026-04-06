import os
import re
import json
import tiktoken
from PyPDF2 import PdfReader

# -------------------------- 完全适配你的4分类文件夹配置（不用修改） --------------------------
# 项目路径（100%匹配你的文件夹结构）
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 知识库根目录
KB_ROOT_PATH = os.path.join(BASE_DIR, "knowledge_base")
# 处理后的结果输出路径
OUTPUT_FILE = os.path.join(BASE_DIR, "output", "full_kb_processed_result.jsonl")

# 分块规则（严格匹配你最初的要求）
INFO_TOKEN_LIMIT = 500    # 资讯类(information)单块最大token
DOC_TOKEN_LIMIT = 800     # 长文档类(其他3个文件夹)单块最大token
OVERLAP_RATIO = 0.1       # 块间保留10%语义重叠，避免上下文断裂

# 强制要求的5个核心元数据（完全匹配验收标准）
REQUIRED_METADATA = ["source", "date", "title", "doi", "block_id"]

# token编码器（通用大模型适配，计算精准无偏差）
TOKEN_ENCODER = tiktoken.get_encoding("cl100k_base")

# 支持的文件格式（核心适配你的PDF文件）
SUPPORT_FORMAT = [".pdf"]

# 学术论文章节识别正则（优先按章节拆分，保证语义完整）
CHAPTER_PATTERN = r'^[第\d章\d节]{1,}\s*[^\n]{1,50}$|^\d{1,2}(\.\d{1,2})*\s+[^\n]{1,100}$'

# 4个分类文件夹配置（自动对应你的文件夹，无需修改）
CATEGORY_CONFIG = {
    "information": {"is_info": True, "name": "资讯类"},
    "Historical Daily": {"is_info": False, "name": "历史日报类"},
    "policy_docs": {"is_info": False, "name": "政策文件类"},
    "industry_reports": {"is_info": False, "name": "行业报告类"}
}

# -------------------------- 核心工具函数 --------------------------
def count_tokens(text: str) -> int:
    """精准计算文本的token数量"""
    return len(TOKEN_ENCODER.encode(text))

def extract_metadata_from_filename(filename: str) -> dict:
    """精准适配你的命名格式，提取核心元数据，不符合规范返回空字典"""
    try:
        # 去掉文件后缀，只保留文件名
        file_name_without_suffix = os.path.splitext(filename)[0]
        # 精准匹配你的命名格式：[YYYY_MM]_论文标题_第一作者_发表期刊_DOI
        pattern = r'^\[(\d{4})_(\d{2})\]_(.*?)_(.*?)_(.*?)_(.*?)$'
        match_result = re.match(pattern, file_name_without_suffix)
        
        if not match_result:
            return {}
        
        # 提取对应字段
        year, month, title, first_author, source, doi = match_result.groups()
        return {
            "date": f"{year}-{month}",  # 统一转为标准日期格式YYYY-MM
            "title": title.strip(),
            "first_author": first_author.strip(),
            "source": source.strip(),
            "doi": doi.strip()
        }
    except Exception as e:
        print(f"  ⚠️  文件名解析失败：{filename}，错误：{str(e)}")
        return {}

def read_pdf_content(file_path: str) -> str:
    """优化PDF读取，适配学术论文，兜底异常，保留页码方便溯源"""
    content = ""
    try:
        reader = PdfReader(file_path)
        for page_num, page in enumerate(reader.pages):
            page_text = page.extract_text()
            if page_text:
                # 给每页添加页码标记，后续检索可精准溯源到原文页码
                content += f"[论文第{page_num+1}页]\n{page_text}\n\n"
        return content.strip()
    except Exception as e:
        print(f"  ❌ PDF读取失败：{file_path}，错误：{str(e)}")
        return ""

def split_text_by_semantic(text: str, max_token: int) -> list:
    """语义分块，严格控制token，保留10%重叠，避免上下文断裂"""
    overlap_token = int(max_token * OVERLAP_RATIO)
    chunks = []
    current_chunk = ""
    current_token_count = 0

    # 第一步：优先按章节/段落拆分，适配学术论文结构
    raw_paragraphs = text.split("\n")
    paragraphs = []
    temp_paragraph = ""

    for para in raw_paragraphs:
        para = para.strip()
        if not para:
            if temp_paragraph:
                paragraphs.append(temp_paragraph)
                temp_paragraph = ""
            continue
        # 识别章节标题，单独作为分段节点，保证章节语义完整
        if re.match(CHAPTER_PATTERN, para, flags=re.MULTILINE):
            if temp_paragraph:
                paragraphs.append(temp_paragraph)
            paragraphs.append(para)
            temp_paragraph = ""
        else:
            temp_paragraph += para + " "
    if temp_paragraph:
        paragraphs.append(temp_paragraph)

    # 第二步：按token限制精细化分块，保留语义重叠
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        para_token = count_tokens(para)

        # 单段落超过token上限，按句子拆分
        if para_token > max_token:
            sentences = re.split(r'([。！？\.\n])', para)
            sentences = [''.join(i) for i in zip(sentences[::2], sentences[1::2])] if len(sentences) > 1 else sentences
            for sentence in sentences:
                sentence = sentence.strip()
                if not sentence:
                    continue
                sentence_token = count_tokens(sentence)
                # 单句仍超上限，强制按词语拆分，保证不超token限制
                if sentence_token > max_token:
                    words = re.split(r'([，、, ])', sentence)
                    words = [''.join(i) for i in zip(words[::2], words[1::2])] if len(words) > 1 else words
                    for word in words:
                        word = word.strip()
                        if not word:
                            continue
                        word_token = count_tokens(word)
                        if current_token_count + word_token <= max_token:
                            current_chunk += word
                            current_token_count += word_token
                        else:
                            if current_chunk:
                                chunks.append(current_chunk.strip())
                            # 保留10%语义重叠，避免上下文断裂
                            overlap_content = current_chunk[-overlap_token:] if current_token_count >= overlap_token else current_chunk
                            current_chunk = overlap_content + word
                            current_token_count = count_tokens(current_chunk)
                    continue

                # 正常拼接句子
                if current_token_count + sentence_token <= max_token:
                    current_chunk += sentence
                    current_token_count += sentence_token
                else:
                    if current_chunk:
                        chunks.append(current_chunk.strip())
                    overlap_content = current_chunk[-overlap_token:] if current_token_count >= overlap_token else current_chunk
                    current_chunk = overlap_content + sentence
                    current_token_count = count_tokens(current_chunk)
            continue

        # 正常拼接段落
        if current_token_count + para_token <= max_token:
            current_chunk += para + "\n"
            current_token_count += para_token
        else:
            if current_chunk:
                chunks.append(current_chunk.strip())
            overlap_content = current_chunk[-overlap_token:] if current_token_count >= overlap_token else current_chunk
            current_chunk = overlap_content + para + "\n"
            current_token_count = count_tokens(current_chunk)

    # 加入最后一个分块
    if current_chunk.strip():
        chunks.append(current_chunk.strip())

    return chunks

# -------------------------- 主执行流程 --------------------------
def main():
    print("🚀 开始执行全量知识库预处理脚本（4分类文件夹）...")
    # 校验知识库根目录是否存在
    if not os.path.exists(KB_ROOT_PATH):
        print(f"❌ 错误：知识库根目录不存在，请检查路径 {KB_ROOT_PATH}")
        return
    
    # 自动创建输出文件夹
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    
    # 统计变量初始化
    total_file_count = 0       # 总文件数
    valid_file_count = 0        # 处理成功的文件数
    failed_file_count = 0       # 处理失败/跳过的文件数
    valid_chunk_count = 0       # 生成的合规分块数
    content_set = set()         # 去重集合，避免重复分块

    # 遍历4个分类文件夹
    for category, config in CATEGORY_CONFIG.items():
        category_path = os.path.join(KB_ROOT_PATH, category)
        if not os.path.exists(category_path):
            print(f"⚠️  分类目录不存在，跳过：{category}")
            continue
        
        print(f"\n📂 正在处理分类：{config['name']}（路径：{category}）")
        # 遍历分类下的所有文件
        for filename in os.listdir(category_path):
            file_path = os.path.join(category_path, filename)
            file_ext = os.path.splitext(filename)[1].lower()

            # 跳过文件夹和非PDF格式的文件
            if os.path.isdir(file_path) or file_ext not in SUPPORT_FORMAT:
                continue

            total_file_count += 1
            print(f"  📄 正在处理第{total_file_count}个文件：{filename}")

            # 1. 从文件名提取元数据，不符合规范直接跳过
            metadata = extract_metadata_from_filename(filename)
            if not metadata:
                print(f"  ⚠️  文件名不符合规范，跳过该文件")
                failed_file_count += 1
                continue

            # 2. 读取PDF全文内容
            full_content = read_pdf_content(file_path)
            if not full_content:
                print(f"  ⚠️  PDF内容为空/读取失败，跳过该文件")
                failed_file_count += 1
                continue

            # 3. 按分类执行对应分块规则
            max_token = INFO_TOKEN_LIMIT if config["is_info"] else DOC_TOKEN_LIMIT
            chunk_list = split_text_by_semantic(full_content, max_token)
            if not chunk_list:
                print(f"  ⚠️  分块结果为空，跳过该文件")
                failed_file_count += 1
                continue

            # 4. 绑定元数据，过滤无效分块
            for block_index, chunk_content in enumerate(chunk_list):
                # 过滤空块
                chunk_content = chunk_content.strip()
                if not chunk_content:
                    continue
                # 去重：完全重复的内容只保留一次
                if chunk_content in content_set:
                    continue
                content_set.add(chunk_content)

                # 生成唯一block_id，保证可溯源
                block_id = f"{metadata['source']}_{metadata['date']}_{metadata['title']}_block_{block_index+1}"
                # 完整分块数据，包含所有强制元数据
                chunk_full_data = {
                    "block_id": block_id,
                    "source": metadata["source"],
                    "date": metadata["date"],
                    "title": metadata["title"],
                    "doi": metadata["doi"],
                    "first_author": metadata["first_author"],
                    "category": config["name"],
                    "token_count": count_tokens(chunk_content),
                    "content": chunk_content
                }

                # 校验5个核心元数据是否完整，不完整直接过滤
                missing_fields = [field for field in REQUIRED_METADATA if field not in chunk_full_data or not chunk_full_data[field]]
                if missing_fields:
                    continue

                # 写入最终结果文件（jsonl格式，可直接用于向量数据库入库）
                with open(OUTPUT_FILE, "a", encoding="utf-8") as f:
                    f.write(json.dumps(chunk_full_data, ensure_ascii=False) + "\n")
                valid_chunk_count += 1

            valid_file_count += 1
            print(f"  ✅ 处理完成，生成{len(chunk_list)}个分块")

    # 执行完成，打印最终统计结果
    print(f"\n=====================================")
    print("✅ 全量4分类PDF预处理执行完成！")
    print(f"📊 最终统计结果：")
    print(f"  扫描到的总PDF文件数：{total_file_count} 个")
    print(f"  处理成功的文件数：{valid_file_count} 个")
    print(f"  处理失败/跳过的文件数：{failed_file_count} 个")
    print(f"  生成合规分块总数：{valid_chunk_count} 个")
    print(f"📦 处理结果输出路径：{OUTPUT_FILE}")
    print(f"💡 提示：输出的jsonl文件可直接用于向量数据库入库，搭建RAG检索系统")
    print("=====================================")

if __name__ == "__main__":
    main()