from sqlalchemy import BigInteger, Column, Integer, MetaData, String, Table, Text

meta = MetaData()
# 上线和退回，每次一行。时间是毫秒
job = Table(
    "deploy_job", meta,
    Column("id", String(12), primary_key=True),
    Column("what", String(4), nullable=False),  # up 换上，back 退回
    Column("commit", String(40), nullable=False),  # 换上哪一版，退回的写空
    Column("title", String(200), nullable=False),
    Column("state", String(8), nullable=False),  # fetch 等着下载，asked 等服务器换，done 好了，failed 没成
    Column("text", String(300), nullable=False),
    Column("said", Text),  # text 的其他语言，{语言: 文字} 的 JSON。旧版不看
    Column("place", String(200), nullable=False),  # 换好以后服务器上的位置，用来认出线上是哪一版
    Column("tries", Integer, nullable=False),
    Column("at", BigInteger, nullable=False), Column("ended", BigInteger),
    Column("turn", Integer, unique=True),  # 没做完的是 1，做完了清空。唯一，所以同时只有一件
)
