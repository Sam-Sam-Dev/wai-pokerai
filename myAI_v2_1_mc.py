"""v2_1 opponent classifier; Monte Carlo equity policy.

Requires opponent_v2_1_pilot_20261202.pth beside this file.
"""
from opponent_comparison import OpponentBot, defaultAI

bot = OpponentBot('v2_1', monte_carlo=True)
bot.load()
myAI = bot.myAI
