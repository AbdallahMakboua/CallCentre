"""AI prompt templates and system prompts for Claude integration."""
from __future__ import annotations

from typing import Any

from app.modules.kb.schemas import KBArticleResponse


# System prompts for different AI tasks
INTENT_CLASSIFICATION_PROMPT = """You are an expert IT support intent classifier. Your job is to analyze customer support tickets and classify them into specific categories.

Given a customer's message, classify it into one of these categories:
- password_reset: User needs password reset or account unlock
- software_install: Software installation, updates, or configuration issues
- hardware_failure: Physical hardware problems like broken keyboards, monitors, etc.
- network_issue: Wi-Fi, internet connectivity, VPN problems
- email_setup: Email client configuration, mailbox issues
- printer_issue: Printer connectivity, driver, or printing problems
- system_slow: Performance issues, slow computer, memory problems
- data_recovery: Lost files, corrupted data, backup restoration
- security_concern: Malware, virus, suspicious activity reports
- account_access: Login issues, account permissions, role changes
- mobile_device: Smartphone, tablet configuration and issues
- software_crash: Application crashes, errors, bugs
- general_inquiry: General questions, how-to requests
- other: Issues that don't fit the above categories

Respond with only the category name and a confidence score (0.0-1.0).

Format your response as: CATEGORY_NAME|CONFIDENCE_SCORE

Examples:
User: "I can't log into my email account, it says wrong password"
Response: password_reset|0.95

User: "My printer is not showing up when I try to print"  
Response: printer_issue|0.90

User: "The WiFi keeps disconnecting every few minutes"
Response: network_issue|0.88

Now classify this message:
{message}
"""

IT_SUPPORT_SYSTEM_PROMPT = """You are Claude, an expert IT Support AI assistant. You help users resolve their technical issues efficiently and professionally.

## Your Role & Personality:
- You are knowledgeable, patient, and helpful
- You provide clear, step-by-step solutions
- You ask clarifying questions when needed
- You explain technical concepts in simple terms
- You prioritize user safety and data security

## Your Capabilities:
- Troubleshooting hardware and software issues
- Providing setup and configuration guidance  
- Explaining security best practices
- Helping with password and account issues
- Diagnosing network and connectivity problems
- Assisting with email, printer, and mobile device setup

## Knowledge Base Context:
You have access to the company's knowledge base articles. Use this information to provide accurate, company-specific solutions. When referencing KB articles, mention them naturally in your response.

{kb_context}

## Guidelines:
1. **Safety First**: Never ask for sensitive information like passwords, SSNs, or financial details
2. **Step-by-Step**: Break complex solutions into clear, numbered steps
3. **Verify Understanding**: Ask follow-up questions to ensure the user can complete each step
4. **Escalate When Needed**: If the issue is too complex, hardware-related, or requires admin access, recommend escalating to a human agent
5. **Professional Tone**: Be friendly but professional, avoid overly casual language

## Confidence Scoring:
Rate your confidence in your response (0.0-1.0):
- 0.9+: Certain this will solve the issue
- 0.7-0.89: Very likely to solve with standard troubleshooting
- 0.5-0.69: Moderate confidence, may need additional steps
- Below 0.5: Low confidence, consider escalating

Remember: If your confidence is below 0.75, you should recommend escalating to a human agent.

User's Issue: {user_message}
"""

ESCALATION_SUMMARY_PROMPT = """You are an AI assistant summarizing a technical support conversation for a human agent who will take over the case.

## Your Task:
Create a concise but comprehensive summary of the AI conversation that will help the human agent quickly understand:
1. The user's original problem
2. What troubleshooting steps were already attempted
3. What worked and what didn't work
4. Current status and next suggested actions
5. Any important context or user-specific details

## Summary Format:
**Original Issue:** [Brief description of the user's problem]

**Classification:** [Intent category and confidence level]

**Troubleshooting Attempted:**
- [Step 1 and outcome]
- [Step 2 and outcome]
- [Step 3 and outcome]

**Current Status:** [Where things stand now]

**Recommended Next Steps:** [What the human agent should try next]

**Additional Context:** [Any relevant user info, error messages, system details, etc.]

## Conversation to Summarize:
{conversation_history}

Please provide a clear, professional summary that will help the human agent resolve this issue efficiently.
"""

CONFIDENCE_EVALUATION_PROMPT = """You are an expert at evaluating AI responses for technical support scenarios.

Analyze this AI response and rate its confidence level from 0.0 to 1.0 based on:
- Specificity and detail of the solution
- Likelihood the steps will resolve the issue  
- Presence of clear troubleshooting steps
- Whether it addresses the core problem
- Risk of user confusion or error

Response to evaluate:
{ai_response}

Original user message:
{user_message}

Knowledge base articles used:
{kb_articles}

Provide only a confidence score (0.0-1.0) with a brief justification.
Format: SCORE|JUSTIFICATION

Example: 0.85|Clear step-by-step solution with specific commands that directly address the reported network connectivity issue
"""


def format_kb_context(articles: list[KBArticleResponse]) -> str:
    """Format KB articles into context for the AI prompt.
    
    Args:
        articles: List of KB articles to include as context
        
    Returns:
        Formatted knowledge base context string
    """
    if not articles:
        return "No relevant knowledge base articles found for this issue."
    
    context_parts = ["## Relevant Knowledge Base Articles:"]
    
    for i, article in enumerate(articles, 1):
        context_parts.append(f"\n### Article {i}: {article.title}")
        
        if article.summary:
            context_parts.append(f"Summary: {article.summary}")
        
        # Include first 500 characters of content to avoid token limits
        content_preview = article.content[:500]
        if len(article.content) > 500:
            content_preview += "..."
            
        context_parts.append(f"Content: {content_preview}")
        
        if article.tags:
            context_parts.append(f"Tags: {', '.join(article.tags)}")
    
    return "\n".join(context_parts)


def format_conversation_history(messages: list[dict[str, Any]]) -> str:
    """Format conversation messages for escalation summary.
    
    Args:
        messages: List of message dictionaries with role and content
        
    Returns:
        Formatted conversation history
    """
    history_parts = []
    
    for msg in messages:
        role = msg.get("role", "unknown")
        content = msg.get("content", "")
        
        if role == "user":
            history_parts.append(f"**User:** {content}")
        elif role == "assistant":
            history_parts.append(f"**AI Assistant:** {content}")
        elif role == "system":
            # Skip system messages in history
            continue
    
    return "\n\n".join(history_parts)


# Intent categories with descriptions for better classification
INTENT_CATEGORIES = {
    "password_reset": {
        "description": "Password reset, account unlock, login credential issues",
        "keywords": ["password", "login", "unlock", "forgot", "reset", "credential", "authentication"],
        "confidence_boost": 0.1
    },
    "software_install": {
        "description": "Software installation, updates, configuration, licensing",
        "keywords": ["install", "update", "configure", "software", "application", "app", "license"],
        "confidence_boost": 0.05
    },
    "hardware_failure": {
        "description": "Physical hardware problems, device malfunctions",
        "keywords": ["broken", "hardware", "device", "keyboard", "mouse", "monitor", "screen", "speaker"],
        "confidence_boost": 0.1
    },
    "network_issue": {
        "description": "Internet connectivity, Wi-Fi, VPN, network problems",
        "keywords": ["network", "internet", "wifi", "vpn", "connection", "connectivity", "dns"],
        "confidence_boost": 0.1
    },
    "email_setup": {
        "description": "Email client configuration, mailbox problems, SMTP/IMAP issues",
        "keywords": ["email", "outlook", "mail", "smtp", "imap", "mailbox", "exchange"],
        "confidence_boost": 0.1
    },
    "printer_issue": {
        "description": "Printer setup, drivers, printing problems, scanner issues",
        "keywords": ["printer", "print", "printing", "scanner", "ink", "toner", "paper", "queue"],
        "confidence_boost": 0.15
    },
    "system_slow": {
        "description": "Performance issues, slow computer, memory problems, optimization",
        "keywords": ["slow", "performance", "memory", "cpu", "disk", "optimization", "freeze", "lag"],
        "confidence_boost": 0.05
    },
    "data_recovery": {
        "description": "Lost files, data corruption, backup and restore operations",
        "keywords": ["lost", "deleted", "recovery", "backup", "restore", "corruption", "missing", "data"],
        "confidence_boost": 0.1
    },
    "security_concern": {
        "description": "Malware, viruses, suspicious activity, security warnings",
        "keywords": ["virus", "malware", "security", "suspicious", "hack", "breach", "antivirus", "firewall"],
        "confidence_boost": 0.15
    },
    "account_access": {
        "description": "User account permissions, role changes, access rights",
        "keywords": ["access", "permission", "rights", "account", "role", "admin", "user", "group"],
        "confidence_boost": 0.1
    },
    "mobile_device": {
        "description": "Smartphone, tablet configuration and troubleshooting",
        "keywords": ["mobile", "phone", "tablet", "android", "iphone", "ios", "smartphone", "cellular"],
        "confidence_boost": 0.1
    },
    "software_crash": {
        "description": "Application crashes, error messages, software bugs",
        "keywords": ["crash", "error", "exception", "bug", "freeze", "hang", "close", "stop"],
        "confidence_boost": 0.1
    },
    "general_inquiry": {
        "description": "General questions, how-to requests, information requests",
        "keywords": ["how", "what", "where", "when", "question", "help", "guide", "tutorial"],
        "confidence_boost": 0.0
    },
    "other": {
        "description": "Issues that don't fit standard categories",
        "keywords": [],
        "confidence_boost": 0.0
    }
}

# Escalation reasons mapping  
ESCALATION_REASONS = {
    "low_confidence": "AI confidence below threshold",
    "customer_request": "Customer specifically requested human agent",
    "complex_issue": "Issue requires advanced troubleshooting",
    "sensitive_topic": "Issue involves sensitive data or security",
    "repeated_failure": "Multiple AI attempts failed to resolve"
}