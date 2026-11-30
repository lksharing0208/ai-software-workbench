# Short Drama Vertical Pack

包含选题概念、分集大纲、剧本/分镜拆解和连续性审查。创意稿不代表市场验证，剧本/分镜不代表成片。

`scripts/validate_drama_outline.py` 检查分集 CSV 的必填字段（episode、title、summary、hook）和集号唯一性：

~~~bash
python3 verticals/short-drama/scripts/validate_drama_outline.py outline.csv
~~~

该脚本只验证文件格式，不评价故事质量、市场表现或制作可行性。
