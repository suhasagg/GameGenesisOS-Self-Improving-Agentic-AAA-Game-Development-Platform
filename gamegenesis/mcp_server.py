"""Optional local MCP tool server. Does not expose paid calls or capture."""
from mcp.server.fastmcp import FastMCP
from .agents import Brief,run
from .face import performance
mcp=FastMCP('GameGenesisOS')
@mcp.tool()
def plan_game(title:str,genre:str,premise:str,character_count:int=2)->dict:
    """Generate a bounded, reviewable game production manifest."""
    return run(Brief(title,genre,premise,character_count))
@mcp.tool()
def expression_curves(emotion:str,intensity:float=1.,phoneme:str='SIL')->dict:
    """Generate canonical morph weights from a chosen NPC emotion and phoneme."""
    return performance(0,emotion,intensity,phoneme).json()
if __name__=='__main__': mcp.run()
