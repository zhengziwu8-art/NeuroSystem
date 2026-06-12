"""
[⚪ 遗留] 向量数据库模块（未接线，保留参考）
重要性: ⭐ (遗留代码)
调用方: 无
说明: ChromaDB 客户端封装，已被 src/retrieval/ 下功能更全的 CodeRetriever 和 MemoryStore 替代
"""
import logging
from typing import List, Dict, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

# 尝试导入向量数据库相关库
try:
    import chromadb
    from chromadb.config import Settings as ChromaSettings
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False
    logger.warning("ChromaDB 未安装，向量搜索功能不可用")

try:
    from sentence_transformers import SentenceTransformer
    EMBEDDING_AVAILABLE = True
except ImportError:
    EMBEDDING_AVAILABLE = False
    logger.warning("sentence-transformers 未安装，使用简单文本匹配")


class VectorStore:
    """向量数据库管理器"""
    
    def __init__(self, persist_dir: str = None):
        self.persist_dir = persist_dir or "data/chroma"
        self._client = None
        self._embedding_model = None
        self._collections = {}
        
        self._init_store()
    
    def _init_store(self):
        """初始化向量存储"""
        if not CHROMA_AVAILABLE:
            logger.warning("ChromaDB 不可用，跳过初始化")
            return
        
        try:
            # 确保目录存在
            Path(self.persist_dir).mkdir(parents=True, exist_ok=True)
            
            # 初始化 ChromaDB
            self._client = chromadb.PersistentClient(
                path=self.persist_dir,
                settings=ChromaSettings(anonymized_telemetry=False)
            )
            
            # 初始化 embedding 模型
            if EMBEDDING_AVAILABLE:
                self._embedding_model = SentenceTransformer("all-MiniLM-L6-v2")
                logger.info("Embedding 模型加载成功: all-MiniLM-L6-v2")
            
            # 创建默认集合
            self._init_collections()
            
            logger.info(f"向量数据库初始化成功: {self.persist_dir}")
            
        except Exception as e:
            logger.error(f"向量数据库初始化失败: {e}")
    
    def _init_collections(self):
        """初始化集合"""
        if not self._client:
            return
        
        # 神经元知识库集合
        self._collections["neurons"] = self._client.get_or_create_collection(
            name="neuron_knowledge",
            metadata={"description": "神经元相关知识"}
        )
        
        # 神经科学文献集合
        self._collections["papers"] = self._client.get_or_create_collection(
            name="neuroscience_papers",
            metadata={"description": "神经科学文献摘要"}
        )
        
        # 脑区信息集合
        self._collections["brain_regions"] = self._client.get_or_create_collection(
            name="brain_regions",
            metadata={"description": "脑区结构和功能"}
        )
    
    def _get_embedding(self, text: str) -> List[float]:
        """获取文本的向量表示"""
        if self._embedding_model:
            return self._embedding_model.encode(text).tolist()
        else:
            # 简单的字符级哈希作为后备
            import hashlib
            hash_obj = hashlib.md5(text.encode())
            hex_dig = hash_obj.hexdigest() * 24
            return [int(hex_dig[i:i+2], 16) / 255.0 for i in range(0, 768, 2)][:384]
    
    def add_document(
        self,
        collection_name: str,
        doc_id: str,
        content: str,
        metadata: Dict[str, Any] = None
    ):
        """添加文档到向量库"""
        if not self._client:
            logger.warning("向量数据库不可用")
            return
        
        collection = self._collections.get(collection_name)
        if not collection:
            logger.error(f"集合不存在: {collection_name}")
            return
        
        embedding = self._get_embedding(content)
        
        collection.upsert(
            ids=[doc_id],
            embeddings=[embedding],
            documents=[content],
            metadatas=[metadata or {}]
        )
        
        logger.debug(f"文档已添加: {doc_id}")
    
    def search(
        self,
        collection_name: str,
        query: str,
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """语义搜索"""
        if not self._client:
            logger.warning("向量数据库不可用，返回空结果")
            return []
        
        collection = self._collections.get(collection_name)
        if not collection:
            logger.error(f"集合不存在: {collection_name}")
            return []
        
        query_embedding = self._get_embedding(query)
        
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k
        )
        
        # 格式化结果
        formatted = []
        if results["ids"] and results["ids"][0]:
            for i, doc_id in enumerate(results["ids"][0]):
                formatted.append({
                    "id": doc_id,
                    "content": results["documents"][0][i] if results["documents"] else "",
                    "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                    "distance": results["distances"][0][i] if results["distances"] else 0
                })
        
        return formatted
    
    def search_neurons(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """搜索神经元相关知识"""
        return self.search("neurons", query, top_k)
    
    def search_papers(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """搜索神经科学文献"""
        return self.search("papers", query, top_k)
    
    def search_brain_regions(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """搜索脑区信息"""
        return self.search("brain_regions", query, top_k)
    
    def populate_brain_regions(self):
        """预填充脑区知识库"""
        brain_regions = [
            {
                "id": "ellipsoid_body",
                "content": "Ellipsoid Body (EB) 椭球体是果蝇中央复合体的核心结构，参与视觉处理、空间导航和睡眠调节。它接收来自环形神经元(Ring neurons)的输入，包含多种神经元类型如E-PG, P-EN等。",
                "metadata": {"type": "central_complex", "species": "drosophila"}
            },
            {
                "id": "mushroom_body",
                "content": "Mushroom Body (MB) 蘑菇体是果蝇的学习和记忆中心，由Kenyon细胞组成。它接收来自嗅觉和其他感觉系统的输入，参与联想学习、气味识别和决策。",
                "metadata": {"type": "learning_center", "species": "drosophila"}
            },
            {
                "id": "fan_shaped_body",
                "content": "Fan-shaped Body (FB) 扇形体是中央复合体的一部分，参与运动控制、睡眠和视觉信息整合。它与椭球体紧密连接，形成复杂的神经网络。",
                "metadata": {"type": "central_complex", "species": "drosophila"}
            },
            {
                "id": "protocerebral_bridge",
                "content": "Protocerebral Bridge (PB) 原脑桥是中央复合体的一部分，包含柱状结构，参与方向编码和头部方向感知。P-EN和E-PG神经元在此形成环路。",
                "metadata": {"type": "central_complex", "species": "drosophila"}
            },
            {
                "id": "antennal_lobe",
                "content": "Antennal Lobe (AL) 触角叶是果蝇的初级嗅觉处理中心，接收来自嗅觉感受神经元的输入，经过局部神经元处理后投射到蘑菇体和侧角。",
                "metadata": {"type": "sensory", "species": "drosophila"}
            },
            {
                "id": "optic_lobe",
                "content": "Optic Lobe 视叶是果蝇的视觉处理中心，包含lamina, medulla, lobula和lobula plate四个神经节，处理运动检测、颜色视觉和物体识别。",
                "metadata": {"type": "sensory", "species": "drosophila"}
            }
        ]
        
        if not self._client:
            return
        
        for region in brain_regions:
            self.add_document(
                collection_name="brain_regions",
                doc_id=region["id"],
                content=region["content"],
                metadata=region["metadata"]
            )
        
        logger.info(f"已填充 {len(brain_regions)} 个脑区知识条目")


# 全局实例
_vector_store: Optional[VectorStore] = None


def get_vector_store() -> VectorStore:
    """获取向量存储实例"""
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStore()
    return _vector_store
