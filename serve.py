# serve.py
from agents import Agent, Runner, function_tool, handoff, RunContextWrapper, trace
from agents.extensions import handoff_filters
from agents.handoffs import HandoffInputData
from flask import Flask, request, jsonify
from flask_cors import CORS
import asyncio
import os
from dotenv import load_dotenv
load_dotenv()

from prompt import (
    MANAGER_INSTRUCTION, 
    PRODUCT_INSTRUCTION, 
    SHOP_INFORMATION_INSTRUCTION
)
from rag import product_rag, shop_info_rag

app = Flask(__name__)
CORS(app)

def custom_input_filter(input_data: HandoffInputData) -> HandoffInputData:
    """Custom filter for handoff input data processing"""
    return input_data

# Product Agent with RAG capabilities
product_agent = Agent(
    name="product",
    instructions=PRODUCT_INSTRUCTION,
    tools=[
        product_rag,
    ]
)

# Shop Information Agent with RAG capabilities
shop_information_agent = Agent(
    name="shop_information",
    instructions=SHOP_INFORMATION_INSTRUCTION,
    tools=[
        shop_info_rag
    ]
)

# Manager Agent coordinating agents
manager_agent = Agent(
    name="manager",
    instructions=MANAGER_INSTRUCTION,
    handoffs=[
        handoff(
            product_agent,
            input_filter=custom_input_filter,
        ),
        handoff(
            shop_information_agent,
            input_filter=custom_input_filter,
        )
    ]
)

# Conversation history storage
conversation_history = {}

@app.route("/", methods=["GET"])
def index():
    """Root endpoint"""
    return jsonify({
        "status": "running",
        "endpoints": {
            "chat": "/chat [POST]",
            "health": "/health [GET]", 
            "stats": "/stats [GET]"
        }
    })

@app.route("/chat", methods=["POST"])
def chat():
    """chat endpoint with RAG processing"""
    data = request.json
    query = data.get("message", "")
    thread_id = data.get("thread_id", "1")

    if not query:
        return jsonify({"error": "Missing query parameter"}), 400

    # Initialize conversation history for new threads
    if thread_id not in conversation_history:
        conversation_history[thread_id] = []

    try:
        with trace(workflow_name="RAG_Conversation", group_id=thread_id):
            # Prepare conversation context
            new_input = conversation_history[thread_id] + [
                {"role": "user", "content": query}
            ]

            # Run manager agent with RAG capabilities
            result = asyncio.run(Runner.run(manager_agent, new_input))

            # Update conversation history
            conversation_history[thread_id] = new_input + [
                {"role": "assistant", "content": str(result.final_output)}
            ]

            # Log processing details for monitoring
            print(f"RAG processed query: {query}")
            print(f"Thread ID: {thread_id}")
            print(f"Response length: {len(str(result.final_output))}")

        return jsonify({
            "role": "assistant",
            "content": str(result.final_output),
            "enhanced": True,  # Flag to indicate processing
            "thread_id": thread_id
        })

    except Exception as e:
        print(f"Error in chat processing: {e}")
        return jsonify({
            "error": "Internal server error during processing",
            "details": str(e)
        }), 500

@app.route("/health", methods=["GET"])
def health_check():
    """Health check endpoint for monitoring"""
    return jsonify({
        "status": "healthy",
        "rag": True,
        "agents": ["manager", "product", "shop_information"]
    })

@app.route("/stats", methods=["GET"]) 
def conversation_stats():
    """Get conversation statistics"""
    return jsonify({
        "active_threads": len(conversation_history),
        "total_messages": sum(len(messages) for messages in conversation_history.values()),
        "rag_features": [
            "Query rewriting",
            "Information need assessment", 
            "Multi-source retrieval",
            "Response quality evaluation",
            "Iterative refinement"
        ]
    })

if __name__ == "__main__":
    print("Starting RAG Server with Gemini...")
    print("Features: Query rewriting, Multi-source retrieval, Quality evaluation")
    app.run(host="0.0.0.0", port=5001, debug=True)