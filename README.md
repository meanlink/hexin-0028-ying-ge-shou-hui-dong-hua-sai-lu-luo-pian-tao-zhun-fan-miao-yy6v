# 影格 · 手绘动画赛璐珞片套准返描

虚构的南岸手绘修复室有一位描线师、两位套准检验员和一位交接负责人。描线师用同一镜头的四角检查点记录透明片两轴的偏移。先前的做法是将数据写入每镜头一张表，页角翘曲和整片平移容易混判，返描后的手记经常覆盖初测，隔班也难确认哪些取样已获放行。这里用冻结的同镜头参考区分常见走位与局部变形。验收结果流向合成排班。

## 启动

```sh
cp .env.example .env
docker compose up -d --build --wait
curl -s http://localhost:18377/health
docker compose exec -T backend python -m scripts.seed_demo
```

网关在 18377，API 直连在 19377，数据库在 17877，均绑定到本机。用 `/openapi.json` 查阅路由与契约。调用 `POST /auth/login` 提交 JSON 用户名和密码，其后的 API 请求使用 `Authorization: Bearer <access_token>`。

| 角色 | 演示账户 | 演示密码 | 工作 |
|---|---|---|---|
| admin | admin | admin-hexin-demo | 建镜头、冻结参考、录入与送检 |
| operator | operator | operator-hexin-demo | 录入四角偏差、送检、上传返描取样 |
| viewer | viewer | viewer-hexin-demo | 查初测和返描的留档结果 |

动手本地开发可先用 Compose 启动 DB 和 Redis。将 `DATABASE_URL`、`REDIS_URL` 指向本地服务后，在 backend 下安装 requirements 并运行 `uvicorn main:app` 和 `python -m core.queue_worker`。默认 `SEED_DEMO=true`。关闭演示数据后可通过建镜头和录入参考接口开始全新的批次。纯后端采用 Python 3.11、FastAPI、PostgreSQL、Redis、Nginx。许可证见 LICENSE。

## 08:30 镜头 CELL-17

1. 交接员查 `GET /shots/CELL-17/reference`，确认纸鸢镜头的 41–47 帧各有四角完整检查点。
2. 负责人调用 `POST /shots/CELL-17/reference/freeze` 冻结七帧参考。
3. 08:50 检验员向 `POST /shots/CELL-17/captures` 提交第 57 帧，取样目的为 `inspection`，四角中东南角横向偏差为 5.5 px。
4. 调用 `POST /captures/{sample_id}/check`，判定在同一次请求内写回；从 `GET /jobs/{job_id}` 或 `GET /captures/{sample_id}`（含 `check` 与 `redraw_ticket`）查看局部变形标记。
5. 09:15 通过 `GET /shots/CELL-17/redraws` 查看返描单，向 `POST /redraws/{ticket_id}/capture` 提交返描点位。单上的 `corner_plan.this_pass` 与 `corner_plan.next_pass` 指出这趟先揭哪个角、哪个角留到下一趟。
6. 对新的 sample 送检。合格后同一返描单释放，旧帧与旧残差保留可查；只修好一个角时，单上只把修好的角移入 `corner_plan.resolved`，剩下的角继续派。
7. 如果整片横向偏差达到 4.5 px，即使残差接近零，仍因超过 3 px 的同镜头容差开单。

`points` 是包含四个对象的数组。每项包括 `corner`（`nw`、`ne`、`sw`、`se`）、`x_error_px`、`y_error_px`。SQL 对帧号和版本设界，锁单与返回结果在同一事务写回。同一张 sample 被重复送检（两人同时提交，或交班中断后重试）时，返回的是同一份 job 与同一张返描单。

## 套准模型

四角的横纵偏差形成八维向量。使用冻结参考帧拟合两个 PCA 主成分。新点位投影回原空间后，局部变形以重建 RMSE 衡量，阈值取 `0.1 × 允许行程` 与参考残差 P90 的 1.5 倍中较大值。原幅的允许行程为 3 px 时该下限即 0.3 px；双倍分辨率稿的读数与允许行程同时翻倍，判定因此与原幅一致。单纯平移由重建向量最大绝对偏移另外校验。输出残差、阈值、最大偏差角、累计解释方差、判定和 `warped_corners`（按 peeling 顺序排好的翘角）。参考样本至少六组，且须有两个可辨识的变化方向。样本排序固定，PCA 使用完整 SVD。

返描单一趟只揭一个角：`se` 先揭（颜料干透后容易裂），`nw` 留到下一趟（要接下一帧的轮廓）；其余角按 `se`、`nw`、`sw`、`ne` 的顺序排。

领域实体与状态约束在 `backend/migrations`（返描角计划见 `050_redraw_corner_plan.sql`）。四角枚举声明在 `contracts.py`、`fiducials.py` 和 SQL。样本和返描状态由 `captures.py`、`evaluations.py`、`redraws.py` 写入，算法见 `pca_alignment.py`，单测在 `backend/tests`。
