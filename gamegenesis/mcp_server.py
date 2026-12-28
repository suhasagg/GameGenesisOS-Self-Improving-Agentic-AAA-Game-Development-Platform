"""Optional local MCP tool server. Does not expose paid calls or capture."""
from mcp.server.fastmcp import FastMCP
from .agents import Brief,run
from .face import performance
from .gamebuild import compile_game
mcp=FastMCP('GameGenesisOS')
@mcp.tool()
def plan_game(title:str,genre:str,premise:str,character_count:int=2)->dict:
    """Generate a bounded, reviewable game production manifest."""
    return run(Brief(title,genre,premise,character_count))
@mcp.tool()
def expression_curves(emotion:str,intensity:float=1.,phoneme:str='SIL')->dict:
    """Generate canonical morph weights from a chosen NPC emotion and phoneme."""
    return performance(0,emotion,intensity,phoneme).json()
@mcp.tool()
def playable_manifest(title:str,genre:str,premise:str,seed:int=42,difficulty:str='normal',theme:str='auto')->dict:
    """Compile a bounded playable 3D world, NPC and quest manifest without writing files or spending credits."""
    config,report=compile_game(Brief(title,genre,premise),seed=seed,difficulty=difficulty,theme=theme)
    return {'config':config,'report':report}
@mcp.tool()
def aaa_graphics_plan(title:str,genre:str,premise:str,profile:str="performance60",seed:int=42)->dict:
    """Plan high-fidelity UE5 production without importing assets, spending credits or claiming hardware performance."""
    from .aaa import graphics_plan
    game,_=compile_game(Brief(title,genre,premise),seed=seed)
    return graphics_plan(profile,game)
if __name__=='__main__': mcp.run()
