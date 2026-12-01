"""Public service exports, loaded on demand to avoid import-order cycles."""
from importlib import import_module

_EXPORTS = {
    "AccountService": "account_service",
    "AIService": "ai_service",
    "AnalysisService": "analysis_service",
    "ApiKeyService": "api_key_service",
    "ApiToolService": "api_tool_service",
    "AppConfigService": "app_config_service",
    "AppService": "app_service",
    "AssistantAgentService": "assistant_agent_service",
    "AudioService": "audio_service",
    "BaseService": "base_service",
    "BuiltinAppService": "builtin_app_service",
    "BuiltinToolService": "builtin_tool_service",
    "ConversationService": "conversation_service",
    "CosService": "cos_service",
    "DatasetService": "dataset_service",
    "DocumentService": "document_service",
    "EmbeddingsService": "embeddings_service",
    "FaissService": "faiss_service",
    "IndexingService": "indexing_service",
    "JiebaService": "jieba_service",
    "JwtService": "jwt_service",
    "KeywordTableService": "keyword_table_service",
    "LanguageModelService": "language_model_service",
    "OAuthService": "oauth_service",
    "OpenAPIService": "openapi_service",
    "PlatformService": "platform_service",
    "ProcessRuleService": "process_rule_service",
    "RetrievalService": "retrieval_service",
    "SegmentService": "segment_service",
    "UploadFileService": "upload_file_service",
    "VectorDatabaseService": "vector_database_service",
    "WebAppService": "web_app_service",
    "WechatService": "wechat_service",
    "WorkflowService": "workflow_service",
}
__all__ = list(_EXPORTS)


def __getattr__(name):
    module = _EXPORTS.get(name)
    if module is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(f".{module}", __name__), name)
    globals()[name] = value
    return value


def __dir__():
    return sorted(set(globals()) | set(__all__))
