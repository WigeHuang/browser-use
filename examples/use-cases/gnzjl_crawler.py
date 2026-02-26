"""
同花顺概念资金净流入页面 AI 爬虫示例（进阶版）。

流程：
1. 打开概念资金净流入页，提取板块（概念）列表（含链接）；
2. 对每个板块：点击板块名进入成分股列表页，提取涨幅最高的 10 只股票；
3. 最终输出：每个板块信息加上该板块涨幅前 10 的股票。

前置：.env 中配置 DEEPSEEK_API_KEY。
运行：uv run examples/use-cases/gnzjl_crawler.py
"""

import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from dotenv import load_dotenv

load_dotenv()

from browser_use import Agent, Browser, Tools
from browser_use.llm import ChatDeepSeek

URL = "https://data.10jqka.com.cn/funds/gnzjl/"

# 处理的板块数量（从表格前 N 条取）
NUM_SECTORS = 5
# 每个板块取涨幅前几的股票
TOP_STOCKS_PER_SECTOR = 10


def _format_final_output(history) -> str:
	"""从 history 的 final_result 或 action_results 拼出最终 Markdown。"""
	result = history.final_result()
	if result and ("http" in result or "板块" in result or "概念" in result):
		return result.strip()

	parts = []
	for ar in history.action_results() or []:
		if not ar or not getattr(ar, "extracted_content", None):
			continue
		content = (ar.extracted_content or "").strip()
		if not content or len(content) < 20:
			continue
		if content in "".join(parts):
			continue
		parts.append(content)

	if not parts:
		return result or "未获取到提取内容。"
	return "\n\n---\n\n".join(parts)


async def main():
	browser = Browser(
		headless=False,
		allowed_domains=["*.10jqka.com.cn", "10jqka.com.cn"],
		enable_default_extensions=False,
		minimum_wait_page_load_time=0.1,
		wait_for_network_idle_page_load_time=0.3,
		wait_between_actions=0.2,
	)

	tools = Tools(exclude_actions=["write_file", "replace_file", "read_file"])

	task = f"""
打开 {URL}，按以下步骤执行：

1) 在概念资金净流入一览页，用 extract 提取表格前 {NUM_SECTORS} 条板块（概念）。
   - 提取时设置 extract_links=True，以便拿到每个「概念」的链接。
   - 字段至少包含：概念名称、概念链接(完整 URL)。

2) 对每一个板块（共 {NUM_SECTORS} 个）：
   - 点击该板块的「概念」名称，进入该板块的成分股/股票列表页；
   - 在该页用 extract 提取「涨幅最高的 {TOP_STOCKS_PER_SECTOR} 只股票」。
     若页面有涨跌幅列，按涨跌幅从高到低取前 {TOP_STOCKS_PER_SECTOR} 只；若无排序则取列表前 {TOP_STOCKS_PER_SECTOR} 只。
   - 在本次 extract 的返回内容中注明当前页面 URL（板块成分股列表页的地址），便于后续做成可点击链接；
   - 使用 go_back 返回概念资金净流入一览页，再处理下一个板块。

3) 全部板块处理完后，用 done 提交最终汇总。汇总格式要求：
   - 每个板块单独一段；
   - 板块标题使用 Markdown 链接：[板块名称](该板块成分股列表页的 URL)，点击可进入板块内股票列表；
   - 标题下方列出该板块涨幅最高的 {TOP_STOCKS_PER_SECTOR} 只股票（股票名、涨跌幅等关键信息）。

不要保存文件，只通过 done 的 extracted_content 输出上述汇总。
"""

	agent = Agent(
		task=task,
		llm=ChatDeepSeek(api_key=os.getenv('DEEPSEEK_API_KEY'), model='deepseek-chat'),
		browser=browser,
		tools=tools,
		use_vision=False,
		flash_mode=True,
		max_steps=60,
	)

	history = await agent.run()

	output = _format_final_output(history)
	print("\n" + "=" * 60 + "\n最终输出（板块名可点击进入板块内股票列表）\n" + "=" * 60 + "\n")
	print(output)
	print("\n" + "=" * 60)
	print(f"步骤数: {history.number_of_steps()}, 完成: {history.is_done()}")


if __name__ == "__main__":
	asyncio.run(main())
