"""
Vertex AI ADK Wrapper — Lightweight Agent Framework
===================================================
Provides the `LlmAgent` base class using the official Vertex AI Python SDK.
Configures Gemini 1.5 Flash for high-speed, low-cost extraction with strict
Pydantic schema enforcement (Structured Outputs).
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Type, TypeVar

from google import genai
from pydantic import BaseModel

from backend.core.config import Settings

logger = logging.getLogger(__name__)

# Generic type for the expected Pydantic schema
T = TypeVar("T", bound=BaseModel)

class LlmAgent:
    """
    Base class for CIRO ADK agents.

    Initialises the Vertex AI environment and provides a helper for strict
    JSON extraction using Gemini 1.5 Flash.
    """

    def __init__(self, model_name: str = "gemini-2.0-flash") -> None:
        """Initialise Vertex AI or AI Studio client."""
        self.settings = Settings()
        self.model_name = model_name
        
        # Check for AI Studio key (AGENT_PLATFORM in .env via settings)
        api_key = self.settings.agent_platform

        try:
            if api_key:
                # Use AI Studio (direct Gemini API)
                self.client = genai.Client(api_key=api_key)
                logger.info("Initialised Gemini client via AI Studio (AGENT_PLATFORM).")
            else:
                # Use Vertex AI
                if self.settings.google_application_credentials:
                    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = self.settings.google_application_credentials
                
                self.client = genai.Client(
                    vertexai=True,
                    project=self.settings.gcp_project,
                    location=self.settings.gcp_location
                )
                logger.info("Initialised Gemini client via Vertex AI.")
        except Exception as e:
            logger.warning(f"genai.Client init failed: {e}")

    async def generate_structured(self, prompt: str, response_schema: Type[T]) -> tuple[T, dict[str, Any]]:
        """
        Call Gemini to generate a response matching the provided Pydantic schema.
        
        Args:
            prompt: The instruction and data to process.
            response_schema: A Pydantic class defining the expected output shape.
            
        Returns:
            A tuple of (validated_pydantic_object, raw_thought_process_dict)
            
        Note: The `response_schema` feature in Vertex AI guarantees the output 
        JSON adheres to the schema.
        """
        logger.debug(f"Calling Gemini with schema {response_schema.__name__}")
        
        # We instruct Gemini to return JSON adhering to the OpenAPI schema of the model
        schema_dict = response_schema.model_json_schema()
        
        # Note: In standard vertexai SDK, structured output uses `response_schema` in config,
        # but the specific API format expects an instance of vertexai.generative_models.Schema.
        # Since we're bridging Pydantic to Vertex AI, it's often easier to ask for application/json 
        # and validate afterwards if strict SDK schema building is verbose, but we will 
        # use the native JSON mode.
        config = genai.types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.1,  # Low temperature for highly deterministic extraction
        )

        # Enhance prompt to ensure the model outputs valid JSON for the schema
        full_prompt = (
            f"{prompt}\n\n"
            f"You MUST return ONLY a valid JSON object that exactly matches this schema:\n"
            f"{json.dumps(schema_dict, indent=2)}\n\n"
            f"Do not include any markdown formatting or code blocks. Just the raw JSON object."
        )

        try:
            response = await self.client.aio.models.generate_content(
                model=self.model_name,
                contents=full_prompt, 
                config=config
            )
            
            raw_text = response.text
            # Clean up potential markdown formatting if the model disobeys
            if raw_text.startswith("```json"):
                raw_text = raw_text.replace("```json", "", 1).rstrip("`").strip()
            elif raw_text.startswith("```"):
                raw_text = raw_text.replace("```", "", 1).rstrip("`").strip()
                
            parsed_json = json.loads(raw_text)
            validated_obj = response_schema.model_validate(parsed_json)
            
            # Construct an ADK-style reasoning trace for the AgentStep record
            thought_process = {
                "reasoning_steps": [
                    {"step": "Schema Extraction", "schema": response_schema.__name__}
                ],
                "tool_calls": [],
                "intermediate_outputs": {"raw_json": parsed_json},
                "usage_metadata": getattr(response, "usage_metadata", None)
            }
            
            return validated_obj, thought_process

        except Exception as e:
            logger.error(f"LLM Generation failed: {e}")
            raise
