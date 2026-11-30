# Legal Vertical Pack

包含官方法律来源检索、合同条款审查、版本差异和法律风险备忘录。所有法律任务必须确认司法辖区和适用日期；高风险结论由合格律师复核。

`scripts/legal_text_diff.py` 可对两个本地 UTF-8 文本文件生成 unified diff：

~~~bash
python3 verticals/legal/scripts/legal_text_diff.py old.txt new.txt
~~~

该脚本只比较文本行，不判断法律效力、合同风险或附件完整性；审查必须结合完整文件、附件和适用法律。
