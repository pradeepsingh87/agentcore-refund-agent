// AgentCore Policy for the refund agent's Gateway.
//
// Rule in plain English (you can paste this into the console's natural-language
// authoring and compare the generated Cedar with this file):
//   "Only authenticated callers with the refund-agent role may call issue_refund,
//    and only for amounts below 200 USD."
//
// Policies run outside the agent's reasoning loop and check each tool call before
// it executes. Associate the policy engine with the Gateway in LOG-ONLY mode first,
// review the decisions in CloudWatch, then switch the association to ENFORCE.
//
// NOTE: entity and action names depend on your Gateway's generated Cedar schema.
// Replace <GATEWAY_ARN> and confirm the action name (target prefix + "___" + tool)
// against the schema shown in the console before enforcing.

permit (
  principal is AgentCore::OAuthUser,
  action == AgentCore::Action::"RefundTools___issue_refund",
  resource == AgentCore::Gateway::"<GATEWAY_ARN>"
)
when {
  principal.hasTag("role") &&
  principal.getTag("role") == "refund-agent" &&
  context.input.amount < 200
};

// Read-only tools are allowed for any authenticated caller.
permit (
  principal is AgentCore::OAuthUser,
  action in [
    AgentCore::Action::"RefundTools___lookup_order",
    AgentCore::Action::"RefundTools___search_refund_policy"
  ],
  resource == AgentCore::Gateway::"<GATEWAY_ARN>"
);
