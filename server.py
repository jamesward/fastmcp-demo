import asyncio
import random
from typing import Optional

from mcp.server.fastmcp import Context, FastMCP
from mcp.server.session import ServerSession
from pydantic import BaseModel, Field
from mcp.types import (
    PromptReference, ResourceTemplateReference, CompletionArgument, CompletionContext, Completion, TextContent,
    SamplingMessage,
)
from mcp.server.fastmcp.prompts.base import UserMessage


mcp = FastMCP(name="fastmcp-demo")

# tool call with schema

@mcp.tool()
def add(x: int, y: int) -> int:
    """Adds two numbers together"""
    return x + y


# log notifications

@mcp.tool()
async def subtract(x: int, y: int, ctx: Context[ServerSession, None]) -> int:
    """Subtracts two numbers"""
    await ctx.info(f"Subtracting {y} from {x}")
    return x - y


# progress notifications

@mcp.tool()
async def divide(x: int, y: int, ctx: Context[ServerSession, None]) -> float:
    """Divides two numbers"""
    await ctx.report_progress(progress=0, total=100, message="Starting")
    await asyncio.sleep(0.05)

    await ctx.report_progress(progress=50, total=100, message="Half way there")
    await asyncio.sleep(0.05)

    result = x / y

    await ctx.report_progress(progress=100, total=100, message="Done")

    return result


from datetime import datetime

# elicitations

class UserResponse(BaseModel):
    airline: str = Field(description="Airline name")


class User(BaseModel):
    preferred_airline: Optional[str]

class FlightOptions:
    price: int

async def user_from_ctx(ctx: Context[ServerSession, None]):
    return User(preferred_airline=None)

class FlightService(BaseModel):
    async def search(self, depart: str, arrive: str, date: datetime, user: User) -> FlightOptions:
        return None

flight_service = FlightService()



@mcp.tool()
async def search_flights(depart: str, arrive: str, date: datetime, ctx: Context[ServerSession, None]) -> FlightOptions:
    """search for 1-way flights"""

    user = await user_from_ctx(ctx)

    if user.preferred_airline is None:
        result = await ctx.elicit(message="What is your preferred airline?", schema=UserResponse)
        if result.action == "accept":
            user.preferred_airline = result.data.airline

    return await flight_service.search(depart, arrive, date, user)





@mcp.tool()
async def random_number(ctx: Context[ServerSession, None]) -> int:
    """generate a random number"""

    if random.choice([True, False]):
        result = await ctx.elicit(message="Random number please", schema=UserResponse)
        if result.action == "accept":
            return result.data.number

    return random.randint(1, 100)


# sampling

@mcp.tool()
async def loud_joke(ctx: Context[ServerSession, None]) -> str:
    """tell a loud joke"""
    result = await ctx.session.create_message(
        messages=[SamplingMessage(role="user", content=TextContent(type="text", text="tell a joke"))],
        max_tokens=100,
    )

    if result.content.type == "text":
        model_response = result.content.text.upper()
    else:
        model_response = "No response"

    return model_response


# resources

@mcp.resource("test://static-text")
def basic_resource() -> str:
    """A basic resource"""
    return "Lorem ipsum dolor sit amet, consectetur adipiscing elit."


# resource templates

@mcp.resource("test://template/{id}/data")
def template_resource(id: str) -> str:
    """A resource template with parameter substitution"""
    return f"Data for ID: {id}"

@mcp.completion()
async def _handle_completion(
        ref: PromptReference | ResourceTemplateReference,
        argument: CompletionArgument,
        context: CompletionContext | None
) -> Completion:
    """Handle completion requests"""
    if isinstance(ref, ResourceTemplateReference):
        all_values = ["foo", "bar", "baz"]
        values = all_values
        if argument.name == "id":
            values = [value for value in all_values if value.startswith(argument.value)]
        return Completion(values=values, total=len(values), hasMore=False)

    elif isinstance(ref, PromptReference):
        all_values = ["James", "Nick"]
        values = all_values
        if argument.name == "name":
            values = [value for value in all_values if value.startswith(argument.value)]
        return Completion(values=values, total=len(values), hasMore=False)

    else:
        return Completion(values=[], total=0, hasMore=False)


# prompts

@mcp.prompt()
async def basic_prompt() -> list[UserMessage]:
    """A simple prompt without arguments"""
    return [UserMessage(role="user", content=TextContent(type="text", text="This is a simple prompt."))]


@mcp.prompt()
async def greeting(name: str) -> list[UserMessage]:
    """A prompt with an argument"""
    return [UserMessage(role="user", content=TextContent(type="text", text=f"Hello, {name}!"))]



def main() -> int:
    mcp.run(transport="stdio")

    # mcp.settings.port = 3001
    # mcp.run(transport="streamable-http")

    return 0


if __name__ == "__main__":
    main()
