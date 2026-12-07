## Python 3.12 升到 3.13 后，cgi、telnetlib、lib2to3 是否从标准库移除？请逐项用中文回答，限三项。

### 有原文支持的结论

- **cgi 从 Python 3.13 开始被移除为标准库。**
  - 来源：<https://docs.python.org/3.13/whatsnew/3.13.html#summary-release-highlights>
  - 原文：PEP 594 : The remaining 19 “dead batteries” (legacy stdlib modules) have been removed from the standard library: aifc , audioop , cgi , cgitb , chunk , crypt , imghdr , mailcap , msilib , nis , nntplib , ossaudiodev , pipes , sndhdr , spwd , sunau , telnetlib , uu and xdrlib .
- **telnetlib 从 Python 3.13 开始被移除为标准库。**
  - 来源：<https://docs.python.org/3.13/whatsnew/3.13.html#summary-release-highlights>
  - 原文：PEP 594 : The remaining 19 “dead batteries” (legacy stdlib modules) have been removed from the standard library: aifc , audioop , cgi , cgitb , chunk , crypt , imghdr , mailcap , msilib , nis , nntplib , ossaudiodev , pipes , sndhdr , spwd , sunau , telnetlib , uu and xdrlib .
- **lib2to3 从 Python 3.13 开始被移除。**
  - 来源：<https://docs.python.org/3.13/whatsnew/3.13.html#summary-release-highlights>
  - 原文：Remove the 2to3 tool and lib2to3 module (deprecated in Python 3.11).

搜索调用次数：1
