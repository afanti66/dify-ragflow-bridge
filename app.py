"""
Dify 外部知识库 API 桥接服务
将 Dify 的外部知识库 API 请求转发到 RAGflow
"""

import os
import json
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime

from flask import Flask, request, jsonify
from pydantic import BaseModel, Field
import requests
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 配置日志
logging.basicConfig(
    level=getattr(logging, os.getenv('LOG_LEVEL', 'INFO')),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/dify-bridge.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# 配置
RAGFLOW_API_URL = os.getenv('RAGFLOW_API_URL', 'http://192.168.0.86:9380')
RAGFLOW_API_KEY = os.getenv('RAGFLOW_API_KEY', 'ragflow-gDY07PiqgOdiUTRj1LEenr1TvMULzdMutLf6U69biOc')
DIFY_KB_API_KEY = os.getenv('DIFY_KB_API_KEY', 'ragflow-tBh5gePIiob4ayiHtLAQpskwrFlFfvWyVYHIudofe3g')
RAGFLOW_KB_ID = os.getenv('RAGFLOW_KB_ID', '')


# ==================== 数据模型 ====================

class KnowledgeRetrievalRequest(BaseModel):
    """Dify 知识库检索请求模型"""
    query: str = Field(..., description="用户查询")
    retrieval_setting: Dict[str, Any] = Field(default_factory=dict, description="检索设置")
    
    class Config:
        extra = "allow"


class RetrievalSetting(BaseModel):
    """检索设置"""
    search_method: str = Field(default="semantic", description="检索方法: semantic/keyword/hybrid")
    top_k: int = Field(default=5, description="返回结果数量")
    score_threshold: float = Field(default=0.7, description="score阈值")


class DocumentChunk(BaseModel):
    """文档块模型"""
    content: str = Field(..., description="文档内容")
    title: Optional[str] = Field(default=None, description="文档标题")
    score: float = Field(default=0.0, description="相似度分数")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="元数据")


class KnowledgeRetrievalResponse(BaseModel):
    """Dify 知识库检索响应模型"""
    records: List[DocumentChunk] = Field(default_factory=list, description="检索结果")


# ==================== RAGflow API 客户端 ====================

class RAGflowClient:
    """RAGflow API 客户端"""
    
    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.headers = {
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json'
        }
    
    def retrieve(
        self, 
        query: str, 
        kb_id: str,
        top_k: int = 5,
        score_threshold: float = 0.7
    ) -> List[Dict[str, Any]]:
        """
        从 RAGflow 知识库检索文档
        
        Args:
            query: 查询文本
            knowledge_id: 知识库 ID
            top_k: 返回结果数量
            score_threshold: Score阈值
            
        Returns:
            检索结果列表
        """
        try:
            # RAGflow 检索 API 端点
            url = f"{self.base_url}/api/v1/dify/retrieval"
            
            payload = {
                "knowledge_id": kb_id,
                "query": query,
                "retrieval_setting":{
                        "top_k": top_k,
                        "score_threshold":score_threshold
                }
            }
            
            logger.info(f"Calling RAGflow retrieval API: {url}")
            logger.debug(f"Payload: {json.dumps(payload, ensure_ascii=False)}")
            
            response = requests.post(
                url,
                headers=self.headers,
                json=payload,
                timeout=60
            )
            response.raise_for_status()
            
            result = response.json()
            logger.info(f"RAGflow retrieval successful, got {len(result.get('records', []))} results")
            
            return result.get('records', [])
            
        except requests.exceptions.RequestException as e:
            logger.error(f"RAGflow API request failed: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error in RAGflow retrieval: {str(e)}")
            raise
    
    def health_check(self) -> bool:
        """检查 RAGflow 服务健康状态"""
        try:
            url = f"{self.base_url}/api/health"
            response = requests.get(url, timeout=10)
            return response.status_code == 200
        except:
            return False


# 初始化 RAGflow 客户端
ragflow_client = RAGflowClient(RAGFLOW_API_URL, RAGFLOW_API_KEY)


# ==================== API 路由 ====================

@app.route('/health', methods=['GET'])
def health_check():
    """健康检查端点"""
    ragflow_healthy = ragflow_client.health_check()
    return jsonify({
        "status": "healthy" if ragflow_healthy else "degraded",
        "ragflow_connected": ragflow_healthy,
        "timestamp": datetime.now().isoformat()
    })


@app.route('/retrieval', methods=['POST'])
def retrieval():
    """
    Dify 外部知识库检索端点
    
    符合 Dify 外部知识库 API 规范:
    https://docs.dify.ai/guides/knowledge-base/external-knowledge-api
    """
    try:
        # 验证 API Key
        auth_header = request.headers.get('Authorization', '')
        if not auth_header.startswith('Bearer '):
            logger.warning("Missing or invalid Authorization header")
            return jsonify({"error": "Unauthorized"}), 401
        
        api_key = auth_header.replace('Bearer ', '')
        if api_key != DIFY_KB_API_KEY:
            logger.warning("Invalid API key provided")
            return jsonify({"error": "Invalid API key"}), 401
        
        # 解析请求
        data = request.get_json()
        if not data:
            return jsonify({"error": "Invalid JSON body"}), 400
        
        query = data.get('query', '')
        retrieval_setting = data.get('retrieval_setting', {})
        
        if not query:
            return jsonify({"error": "Query is required"}), 400
        
        logger.info(f"Retrieval request - Query: {query[:50]}...")
        
        # 解析检索设置
        top_k = retrieval_setting.get('top_k', 5)
        score_threshold = retrieval_setting.get('score_threshold', 0.7)

        
        # 获取知识库 ID (可以从请求中获取或使用默认值)
        kb_id = data.get('knowledge_id', os.getenv('RAGFLOW_KB_ID', 'default_kb'))
        
        # 调用 RAGflow 检索
        results = ragflow_client.retrieve(
            query=query,
            kb_id=kb_id,
            top_k=top_k,
            score_threshold=score_threshold
        )
        
        # 转换为 Dify 格式
        records = []
        for item in results:
            chunk = DocumentChunk(
                content=item.get('content', ''),
                title=item.get('doc_name', 'Unknown'),
                score=item.get('similarity', score_threshold),
                metadata={
                    'doc_id': item.get('doc_id', ''),
                    'chunk_id': item.get('chunk_id', ''),
                    'doc_name': item.get('doc_name', ''),
                    'positions': item.get('positions', [])
                }
            )
            records.append(chunk)
        
        response = KnowledgeRetrievalResponse(records=records)
        
        logger.info(f"Retrieval completed - Returning {len(records)} records")
        
        return jsonify(response.model_dump())
        
    except Exception as e:
        logger.error(f"Error in retrieval endpoint: {str(e)}", exc_info=True)
        return jsonify({
            "error": "Internal server error",
            "message": str(e)
        }), 500


@app.route('/retrieval', methods=['GET'])
def retrieval_info():
    """检索端点信息"""
    return jsonify({
        "endpoint": "/retrieval",
        "method": "POST",
        "description": "Dify 外部知识库检索 API",
        "headers": {
            "Authorization": "Bearer {your-api-key}",
            "Content-Type": "application/json"
        },
        "request_body": {
            "query": "string (required) - 查询文本",
            "retrieval_setting": {
                "search_method": "semantic|keyword|hybrid (default: semantic)",
                "top_k": "integer (default: 5)",
                "score_threshold": "float (default: 0.7)"
            }
        },
        "response": {
            "records": [
                {
                    "content": "string - 文档内容",
                    "title": "string - 文档标题",
                    "score": "float - 相似度分数",
                    "metadata": "object - 元数据"
                }
            ]
        }
    })


@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Endpoint not found"}), 404


@app.errorhandler(500)
def internal_error(error):
    logger.error(f"Internal server error: {str(error)}")
    return jsonify({"error": "Internal server error"}), 500


# ==================== 主入口 ====================

if __name__ == '__main__':
    # 确保日志目录存在
    os.makedirs('logs', exist_ok=True)
    
    logger.info("=" * 50)
    logger.info("Dify External Knowledge Bridge Service Starting...")
    logger.info(f"RAGflow API URL: {RAGFLOW_API_URL}")
    logger.info("=" * 50)
    
    # 开发模式运行
    app.run(host='0.0.0.0', port=5000, debug=False)
