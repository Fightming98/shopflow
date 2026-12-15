"""认证请求与响应 Schema。"""

import re
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator


class _EmailPayload(BaseModel):
    """带邮箱规范化逻辑的请求基类。"""

    email: EmailStr = Field(max_length=255)

    @field_validator("email")
    @classmethod  # @classmethod 先把函数变成类方法，@field_validator 再把它登记为校验器。
    def normalize_email(cls, value: EmailStr) -> str:
        # 统一小写，使 "A@x.com" 与 "a@x.com" 命中同一条唯一约束。
        return value.lower()


class RegisterRequest(_EmailPayload):
    """API-001 注册请求。"""

    password: str = Field(min_length=8, max_length=64)
    nickname: str = Field(min_length=1, max_length=50)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        # SEC-002：8–64 位（Field 负责长度）且至少包含一个 ASCII 字母和一个数字。
        if re.search(r"[A-Za-z]", value) is None or re.search(r"[0-9]", value) is None:
            raise ValueError("密码必须同时包含字母和数字")
        return value

    @field_validator("nickname")
    @classmethod
    def validate_nickname(cls, value: str) -> str:
        # 去掉首尾空白后仍不能为空，防止用空格绕过 1–50 字符限制。
        nickname = value.strip()
        if not nickname:
            raise ValueError("昵称不能为空")
        return nickname


class LoginRequest(_EmailPayload):
    """API-002 登录请求。"""

    # 登录只限制长度，不套用注册复杂度规则：错误密码统一返回 401，避免泄露密码策略。
    password: str = Field(min_length=1, max_length=64)


class TokenResponse(BaseModel):
    """API-002 登录响应。"""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    # 有效期以秒为单位，与 API_SPEC 的 expires_in=1800 保持一致。
    expires_in: int
