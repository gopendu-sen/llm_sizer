Given this request JSON, derive rubric-aligned features:

{
  "systems_count_estimate": "1|2+|unknown",
  "change_type": "config_only|minor_code|enhancement|new_capability|new_workflow|new_feature|new_app|unknown",
  "integration_level": "none|low|major_customer_integration|unknown",
  "dependencies_level": "low|significant|unknown",
  "architecture_change": "none|moderate|major|unknown",
  "business_lines_impacted": "single|multiple|unknown",
  "testing_scope": "regression_only|regression_plus|unknown",
  "signals": ["short bullet signals (max 6)"]
}

REQUEST_JSON:
{{REQUEST_JSON}}
