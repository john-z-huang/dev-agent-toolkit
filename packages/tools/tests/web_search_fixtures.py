from dev_agent_toolkit_tools.openai import openai_client


def search_response():
    return {
        "id": "resp_synthetic",
        "created_at": 1,
        "model": openai_client.GPT_SOL_MODEL,
        "object": "response",
        "status": "completed",
        "output": [
            {
                "id": "ws_synthetic",
                "type": "web_search_call",
                "status": "completed",
                "action": {
                    "type": "search",
                    "query": "asyncio docs",
                    "sources": [
                        {
                            "type": "url",
                            "url": "https://docs.python.org/3/library/asyncio.html",
                        },
                        {
                            "type": "url",
                            "url": "https://docs.python.org/3/library/asyncio.html",
                        },
                    ],
                },
            },
            {
                "id": "msg_synthetic",
                "type": "message",
                "status": "completed",
                "role": "assistant",
                "content": [
                    {
                        "type": "output_text",
                        "text": "官方文档提供 asyncio 说明。",
                        "annotations": [
                            {
                                "type": "url_citation",
                                "start_index": 0,
                                "end_index": 4,
                                "url": "https://docs.python.org/3/library/asyncio.html",
                                "title": "asyncio",
                            },
                        ],
                    }
                ],
            },
        ],
    }
