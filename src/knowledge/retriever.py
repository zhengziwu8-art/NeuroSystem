"""
[⚪ 遗留] 向量检索器（未接线，保留参考）
重要性: ⭐ (遗留代码，未被任何活跃模块调用)
调用方: 无
说明: 基于 SentenceTransformer 的文本向量检索，已被 src/retrieval/retriever.py（CodeRetriever）替代
"""
from typing import List, Dict, Any, Optional
import os
from sentence_transformers import SentenceTransformer
from ..utils.config import settings
from ..utils.logger import logger


class VectorRetriever:
    """向量检索器 - 用于知识库和文档检索"""
    
    def __init__(self, model_name: str = None):
        """初始化检索器"""
        self.model_name = model_name or settings.EMBEDDING_MODEL
        try:
            self.model = SentenceTransformer(self.model_name)
            logger.info(f"加载嵌入模型: {self.model_name}")
        except Exception as e:
            logger.error(f"加载嵌入模型失败: {e}")
            self.model = None
        
        self.knowledge_base = []
        self._load_knowledge_base()
    
    def _load_knowledge_base(self):
        """加载知识库"""
        kb_path = "data/knowledge_base.txt"
        if os.path.exists(kb_path):
            try:
                with open(kb_path, 'r', encoding='utf-8') as f:
                    self.knowledge_base = [line.strip() for line in f if line.strip()]
                logger.info(f"加载知识库: {len(self.knowledge_base)} 条记录")
            except Exception as e:
                logger.error(f"加载知识库失败: {e}")
    
    def encode(self, text: str):
        """编码文本为向量"""
        if self.model is None:
            return None
        return self.model.encode(text, normalize_embeddings=True)
    
    def search(
        self, 
        query: str, 
        top_k: int = 5,
        threshold: float = 0.3
    ) -> List[Dict[str, Any]]:
        """搜索相关知识
        
        Args:
            query: 查询文本
            top_k: 返回前K个结果
            threshold: 相似度阈值
            
        Returns:
            相关知识列表
        """
        if not self.knowledge_base or self.model is None:
            return []
        
        try:
            query_embedding = self.encode(query)
            kb_embeddings = self.model.encode(self.knowledge_base, normalize_embeddings=True)
            
            # 计算相似度
            similarities = query_embedding @ kb_embeddings.T
            
            # 获取top_k
            top_indices = similarities.argsort()[-top_k:][::-1]
            
            results = []
            for idx in top_indices:
                similarity = float(similarities[idx])
                if similarity >= threshold:
                    results.append({
                        "content": self.knowledge_base[idx],
                        "similarity": similarity
                    })
            
            return results
        
        except Exception as e:
            logger.error(f"知识库搜索失败: {e}")
            return []
    
    def add_to_knowledge_base(self, text: str):
        """添加文本到知识库"""
        if text not in self.knowledge_base:
            self.knowledge_base.append(text)
            logger.info(f"添加到知识库: {text[:100]}")
