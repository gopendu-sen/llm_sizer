from __future__ import annotations
from pydantic import BaseModel, Field
from typing import List, Dict, Optional, Literal

class SizesConfig(BaseModel):
    ordered: List[str]
    ai_estimatable: List[str]
    manual_only: List[str]

class LLMConfig(BaseModel):
    endpoint: str
    model: str
    api_key_env: str = "LLM_API_KEY"
    timeout_s: int = 120
    temperature: float = 0.2
    max_tokens: int = 900

class EmbeddingsConfig(BaseModel):
    endpoint: str
    model: str
    api_key_env: str = "EMBED_API_KEY"
    timeout_s: int = 60

class PromptsConfig(BaseModel):
    rubric_snippet_path: str
    rubric_yaml_path: str = "configs/rubric.yml"
    system_classifier_path: str
    user_classifier_template_path: str
    extractor_system_path: str
    extractor_user_template_path: str
    enricher_system_path: str
    enricher_user_template_path: str

class StorageConfig(BaseModel):
    chroma_dir: str = ".chroma"
    collection: str = "request_past_records_v1"
    distance: str = "cosine"

class ViewConfig(BaseModel):
    name: str
    template: str

class IndexingConfig(BaseModel):
    views: List[ViewConfig]

class QueryView(BaseModel):
    name: str
    weight: float
    top_k: int

class CandidatePoolConfig(BaseModel):
    max_unique_records: int = 80
    final_top_n: int = 40
    score_aggregation: Literal["weighted_sum","max","avg"] = "weighted_sum"
    min_similarity: float = 0.12

class DedupeConfig(BaseModel):
    enabled: bool = True
    strategy: Literal["record_id","semantic"] = "record_id"
    semantic_threshold: float = 0.94

class RetrievalConfig(BaseModel):
    query_views: List[QueryView]
    candidate_pool: CandidatePoolConfig
    dedupe: DedupeConfig

class ExamplePackConfig(BaseModel):
    target_examples: int = 10
    min_examples: int = 8
    max_examples: int = 12

class ExampleRenderingConfig(BaseModel):
    include_record_id: bool = True
    max_bullets_per_example: int = 3
    max_chars_description: int = 180

class ContrastInjectionConfig(BaseModel):
    enabled: bool = True
    count: int = 2
    adjacent_only: bool = True

class DiversificationConfig(BaseModel):
    enforce_label_diversity: bool = True
    max_same_label_ratio: float = 0.80
    contrast_injection: ContrastInjectionConfig = Field(default_factory=ContrastInjectionConfig)

class CurationConfig(BaseModel):
    example_pack: ExamplePackConfig = Field(default_factory=ExamplePackConfig)
    example_rendering: ExampleRenderingConfig = Field(default_factory=ExampleRenderingConfig)
    diversification: DiversificationConfig = Field(default_factory=DiversificationConfig)

class PackSelection(BaseModel):
    mode: Literal["top_n","balanced","boundary","rubric","risk"]
    n_from_top: Optional[int] = None
    allow_contrast_injection: Optional[bool] = None
    per_label_cap: Optional[int] = None
    target_total: Optional[int] = None
    backfill_from_candidate_pool: Optional[bool] = None
    center_label_heuristic: Optional[Literal["top12_mode","top20_mode"]] = None
    adjacent_labels_count: Optional[int] = None
    quotas: Optional[Dict[str,int]] = None
    require_rubric_tags: Optional[bool] = None
    exact_match_count: Optional[int] = None
    one_tag_off_count: Optional[int] = None
    counterexample_count: Optional[int] = None
    always_include_labels: Optional[List[str]] = None
    always_include_count: Optional[int] = None
    big_change_keywords: Optional[List[str]] = None
    keyword_hit_count: Optional[int] = None
    fill_with_nearest: Optional[bool] = None

class PackConfig(BaseModel):
    id: str
    selection: PackSelection

class ClassifiersConfig(BaseModel):
    packs: List[PackConfig]

class EnsembleConfig(BaseModel):
    method: Literal["avg_probs","weighted_avg_probs"] = "avg_probs"
    weights: Dict[str,float] = Field(default_factory=dict)

class OutOfScopeConfig(BaseModel):
    hard_keywords: List[str] = Field(default_factory=list)
    action: Literal["manual","ask_questions_only"] = "manual"

class AutoAssignConfig(BaseModel):
    min_top1_prob: float = 0.60
    min_margin_top1_top2: float = 0.12
    min_agreement: int = 3

class NotConfidentConfig(BaseModel):
    action: Literal["top2_and_questions","manual"] = "top2_and_questions"
    max_questions: int = 4

class GatingConfig(BaseModel):
    out_of_scope: OutOfScopeConfig = Field(default_factory=OutOfScopeConfig)
    auto_assign: AutoAssignConfig = Field(default_factory=AutoAssignConfig)
    if_not_confident: NotConfidentConfig = Field(default_factory=NotConfidentConfig)

class CacheConfig(BaseModel):
    dir: str = ".cache"
    enabled: bool = True

class AppConfig(BaseModel):
    version: str
    sizes: SizesConfig
    llm: LLMConfig
    embeddings: EmbeddingsConfig
    prompts: PromptsConfig
    storage: StorageConfig
    indexing: IndexingConfig
    retrieval: RetrievalConfig
    curation: CurationConfig
    classifiers: ClassifiersConfig
    ensemble: EnsembleConfig
    gating: GatingConfig
    cache: CacheConfig

class RootConfig(BaseModel):
    tshirt_sizer: AppConfig
