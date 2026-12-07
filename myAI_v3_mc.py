"""v3 opponent classifier; Monte Carlo equity policy.

Requires opponent_v3_pilot_20261202.pth beside this file.
"""
from opponent_comparison import OpponentBot, defaultAI

bot = OpponentBot('v3', monte_carlo=True)
bot.load()
myAI = bot.myAI
