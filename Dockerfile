# Dockerfile · pid 19287 交付包复跑镜像（Go 1.22 微服务题 + Python3 验收器）
# 结构照 deliv4_templates/Dockerfile_模板：判分产物一律写 /srv/out，/srv 本体对 runner 只读。
FROM golang:1.26-bookworm

ENV REPORT_DIR=/srv/out \
    CGO_ENABLED=0 \
    GOTOOLCHAIN=local

WORKDIR /srv

# 本包无第三方 Go 依赖（go.mod 只有 module + go 1.22），无需 go mod download；
# 只需补 Python 3 给验收器（verifier.py 只用标准库，运行期不联网）。
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && (useradd -m -u 10001 runner || true)

# 拷判分包（.dockerignore 负责排除 .git / 归档 / 缓存）
COPY . .

RUN mkdir -p /srv/out && chmod 777 /srv/out \
    && chmod -R a+rX /srv

USER 10001

# 复跑入口：参考解全绿（54/54, exit 0）。starter 需 exit 1 → 可加 --target 02_starter 覆盖
CMD ["python3", "04_verifier/verifier.py", "--target", "03_reference/tree"]

# 验证（本机 docker 无 socket 权限，未实跑；提交方在可跑环境复核）：
#   docker build -t 19287-verify . && docker run --rm 19287-verify          # 期望 exit 0（54/54）
#   docker run --rm 19287-verify sh -c 'touch /srv/x'                       # 期望 Permission denied
#   docker run --rm -v $PWD/out:/srv/out 19287-verify                       # 取回判分包
