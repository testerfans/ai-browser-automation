"""
内置数据生成器
执行内置函数生成测试数据（如 $name("CN")、$text(10) 等）

优先使用 Faker 库生成数据，确保数据质量和多样性。
"""

import random
import string
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List
import logging

try:
    from faker import Faker
    FAKER_AVAILABLE = True
except ImportError:
    FAKER_AVAILABLE = False
    print("警告: faker 库未安装，将使用内置简单生成器。建议: pip install faker")

logger = logging.getLogger(__name__)


class DataGenerator:
    """内置数据生成器（优先使用 Faker）"""
    
    def __init__(self):
        """初始化数据生成器"""
        # 初始化 Faker 实例（支持多语言）
        if FAKER_AVAILABLE:
            try:
                self.fake_zh = Faker('zh_CN')  # 中文
                self.fake_en = Faker('en_US')  # 英文
                self.fake = self.fake_zh  # 默认使用中文
            except Exception as e:
                logger.warning(f"Faker 初始化失败: {e}，将使用内置生成器")
                self.fake_zh = None
                self.fake_en = None
                self.fake = None
        else:
            self.fake_zh = None
            self.fake_en = None
            self.fake = None
    
    # 备用姓名库（当 Faker 不可用时）
    CHINESE_SURNAMES = ["张", "王", "李", "赵", "刘", "陈", "杨", "黄", "周", "吴"]
    CHINESE_GIVEN_NAMES = ["伟", "芳", "娜", "秀英", "敏", "静", "丽", "强", "磊", "军"]
    ENGLISH_FIRST_NAMES = ["John", "Mary", "James", "Patricia", "Robert", "Jennifer"]
    ENGLISH_LAST_NAMES = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia"]
    
    def generate(self, expression: str) -> Any:
        """
        执行内置函数生成数据
        
        Args:
            expression: 函数表达式，如 $name("CN")、$text(10) 等
            
        Returns:
            生成的数据值
        """
        expression = expression.strip()
        
        if not (expression.startswith("$") or expression.startswith("@")):
            # 如果不是函数表达式（不以 $ 或 @ 开头），直接返回
            return expression
        
        try:
            # 解析函数名和参数
            func_name, params = self._parse_expression(expression)
            
            # 根据函数名调用相应的生成方法
            if func_name == "name":
                locale = params.get(0, "CN") if params else "CN"
                return self._generate_name(locale)
            
            elif func_name == "text":
                length = int(params.get(0, 10)) if params else 10
                return self._generate_text(length)
            
            elif func_name == "number":
                min_val = int(params.get(0, 0)) if params else 0
                max_val = int(params.get(1, 100)) if params else 100
                return self._generate_number(min_val, max_val)
            
            elif func_name == "email":
                return self._generate_email()
            
            elif func_name == "phone":
                country = params.get(0, "CN") if params else "CN"
                return self._generate_phone(country)
            
            elif func_name == "date":
                format_str = params.get(0, "YYYY-MM-DD") if params else "YYYY-MM-DD"
                return self._generate_date(format_str)
            
            elif func_name == "uuid":
                return self._generate_uuid()
            
            # 新增：地址相关
            elif func_name == "address":
                locale = params.get(0, "CN") if params else "CN"
                return self._generate_address(locale)
            
            elif func_name == "city":
                locale = params.get(0, "CN") if params else "CN"
                return self._generate_city(locale)
            
            elif func_name == "province":
                return self._generate_province()
            
            elif func_name == "postcode":
                return self._generate_postcode()
            
            # 新增：公司相关
            elif func_name == "company":
                locale = params.get(0, "CN") if params else "CN"
                return self._generate_company(locale)
            
            elif func_name == "job":
                locale = params.get(0, "CN") if params else "CN"
                return self._generate_job(locale)
            
            # 新增：身份证号
            elif func_name == "idcard":
                return self._generate_idcard()
            
            # 新增：银行卡号
            elif func_name == "bankcard":
                return self._generate_bankcard()
            
            # 新增：URL 和域名
            elif func_name == "url":
                return self._generate_url()
            
            elif func_name == "domain":
                return self._generate_domain()
            
            # 新增：用户名
            elif func_name == "username":
                return self._generate_username()
            
            # 新增：密码
            elif func_name == "password":
                length = int(params.get(0, 12)) if params else 12
                return self._generate_password(length)
            
            # 新增：颜色
            elif func_name == "color":
                return self._generate_color()
            
            # 新增：IP 地址
            elif func_name == "ipv4":
                return self._generate_ipv4()
            
            elif func_name == "ipv6":
                return self._generate_ipv6()
            
            # 新增：MAC 地址
            elif func_name == "mac":
                return self._generate_mac()
            
            # 新增：时间戳
            elif func_name == "timestamp":
                return self._generate_timestamp()
            
            # 新增：句子和段落
            elif func_name == "sentence":
                locale = params.get(0, "CN") if params else "CN"
                return self._generate_sentence(locale)
            
            elif func_name == "paragraph":
                locale = params.get(0, "CN") if params else "CN"
                return self._generate_paragraph(locale)
            
            else:
                raise ValueError(f"不支持的数据生成函数: {func_name}")
        
        except Exception as e:
            logger.error(f"数据生成失败: {expression}, 错误: {e}")
            raise ValueError(f"数据生成失败: {expression}") from e
    
    def _parse_expression(self, expression: str) -> tuple[str, Dict[int, str]]:
        """
        解析函数表达式
        
        Args:
            expression: 函数表达式，如 $name("CN")、@name("CN")、$text(10)
            
        Returns:
            (函数名, 参数字典)
        """
        # 移除 $ 或 @ 符号（兼容两种格式）
        expression = expression.lstrip("$@")
        
        # 提取函数名
        if "(" not in expression:
            return expression, {}
        
        func_name = expression[:expression.index("(")]
        params_str = expression[expression.index("(") + 1:expression.rindex(")")]
        
        # 解析参数
        params = {}
        if params_str:
            # 简单的参数解析（支持引号字符串和数字）
            parts = self._split_params(params_str)
            for i, part in enumerate(parts):
                part = part.strip()
                # 移除引号
                if part.startswith('"') and part.endswith('"'):
                    params[i] = part[1:-1]
                elif part.startswith("'") and part.endswith("'"):
                    params[i] = part[1:-1]
                else:
                    params[i] = part
        
        return func_name, params
    
    def _split_params(self, params_str: str) -> List[str]:
        """分割参数字符串"""
        # 简单的参数分割（不考虑嵌套引号等复杂情况）
        parts = []
        current = ""
        in_quotes = False
        quote_char = None
        
        for char in params_str:
            if char in ('"', "'") and not in_quotes:
                in_quotes = True
                quote_char = char
                current += char
            elif char == quote_char and in_quotes:
                in_quotes = False
                quote_char = None
                current += char
            elif char == "," and not in_quotes:
                if current.strip():
                    parts.append(current.strip())
                current = ""
            else:
                current += char
        
        if current.strip():
            parts.append(current.strip())
        
        return parts
    
    # ==================== 基础数据生成 ====================
    
    def _generate_name(self, locale: str) -> str:
        """生成姓名（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake_zh:
            if locale.upper() == "CN":
                return self.fake_zh.name()
            elif locale.upper() == "EN" and self.fake_en:
                return self.fake_en.name()
            else:
                return self.fake_zh.name()
        else:
            # 备用方案
            if locale.upper() == "CN":
                surname = random.choice(self.CHINESE_SURNAMES)
                given_name = "".join(random.choices(self.CHINESE_GIVEN_NAMES, k=random.randint(1, 2)))
                return surname + given_name
            elif locale.upper() == "EN":
                first_name = random.choice(self.ENGLISH_FIRST_NAMES)
                last_name = random.choice(self.ENGLISH_LAST_NAMES)
                return f"{first_name} {last_name}"
            else:
                return self._generate_name("CN")
    
    def _generate_text(self, length: int) -> str:
        """生成随机文本（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake_en:
            # Faker 生成字母数字组合
            return self.fake_en.pystr(min_chars=length, max_chars=length)
        else:
            chars = string.ascii_letters + string.digits
            return "".join(random.choices(chars, k=length))
    
    def _generate_number(self, min_val: int, max_val: int) -> int:
        """生成随机数字"""
        if FAKER_AVAILABLE and self.fake:
            return self.fake.random_int(min=min_val, max=max_val)
        else:
            return random.randint(min_val, max_val)
    
    def _generate_email(self) -> str:
        """生成随机邮箱（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake_en:
            return self.fake_en.email()
        else:
            username = self._generate_text(8)
            domains = ["example.com", "test.com", "demo.org"]
            domain = random.choice(domains)
            return f"{username}@{domain}"
    
    def _generate_phone(self, country: str) -> str:
        """生成手机号（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake_zh:
            if country.upper() == "CN":
                return self.fake_zh.phone_number()
            elif self.fake_en:
                return self.fake_en.phone_number()
        
        # 备用方案
        if True:
            if country.upper() == "CN":
                prefix = random.choice(["130", "131", "132", "133", "134", "135", "136", "137", "138", "139",
                                       "150", "151", "152", "153", "155", "156", "157", "158", "159",
                                       "180", "181", "182", "183", "184", "185", "186", "187", "188", "189"])
                suffix = "".join([str(random.randint(0, 9)) for _ in range(8)])
                return prefix + suffix
            else:
                return "".join([str(random.randint(0, 9)) for _ in range(10)])
    
    def _generate_date(self, format_str: str) -> str:
        """生成日期"""
        # 生成随机日期（过去1年到未来1年）
        days_offset = random.randint(-365, 365)
        date = datetime.now() + timedelta(days=days_offset)
        
        # 格式化日期
        format_str = format_str.replace("YYYY", "%Y")
        format_str = format_str.replace("MM", "%m")
        format_str = format_str.replace("DD", "%d")
        format_str = format_str.replace("HH", "%H")
        format_str = format_str.replace("mm", "%M")
        format_str = format_str.replace("ss", "%S")
        
        return date.strftime(format_str)
    
    def _generate_uuid(self) -> str:
        """生成 UUID（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake:
            return self.fake.uuid4()
        else:
            return str(uuid.uuid4())
    
    # ==================== 地址相关 ====================
    
    def _generate_address(self, locale: str) -> str:
        """生成地址（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake_zh:
            if locale.upper() == "CN":
                return self.fake_zh.address()
            elif self.fake_en:
                return self.fake_en.address()
        
        # 备用方案
        if True:
            return "北京市朝阳区建国路88号"
    
    def _generate_city(self, locale: str) -> str:
        """生成城市（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake_zh:
            if locale.upper() == "CN":
                return self.fake_zh.city()
            elif self.fake_en:
                return self.fake_en.city()
        
        # 备用方案
        if True:
            return "北京"
    
    def _generate_province(self) -> str:
        """生成省份（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake_zh:
            return self.fake_zh.province()
        else:
            return "北京市"
    
    def _generate_postcode(self) -> str:
        """生成邮编（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake_zh:
            return self.fake_zh.postcode()
        else:
            return "100000"
    
    # ==================== 公司相关 ====================
    
    def _generate_company(self, locale: str) -> str:
        """生成公司名称（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake_zh:
            if locale.upper() == "CN":
                return self.fake_zh.company()
            elif self.fake_en:
                return self.fake_en.company()
        
        # 备用方案
        if True:
            return "测试科技有限公司"
    
    def _generate_job(self, locale: str) -> str:
        """生成职位（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake_zh:
            if locale.upper() == "CN":
                return self.fake_zh.job()
            elif self.fake_en:
                return self.fake_en.job()
        
        # 备用方案
        if True:
            return "软件工程师"
    
    # ==================== 证件号码 ====================
    
    def _generate_idcard(self) -> str:
        """生成身份证号（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake_zh:
            return self.fake_zh.ssn()
        else:
            # 简单生成18位数字
            return "".join([str(random.randint(0, 9)) for _ in range(18)])
    
    def _generate_bankcard(self) -> str:
        """生成银行卡号（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake_zh:
            return self.fake_zh.credit_card_number()
        else:
            # 简单生成16位数字
            return "".join([str(random.randint(0, 9)) for _ in range(16)])
    
    # ==================== 网络相关 ====================
    
    def _generate_url(self) -> str:
        """生成 URL（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake:
            return self.fake.url()
        else:
            return f"https://example{random.randint(1, 100)}.com"
    
    def _generate_domain(self) -> str:
        """生成域名（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake:
            return self.fake.domain_name()
        else:
            return f"example{random.randint(1, 100)}.com"
    
    def _generate_ipv4(self) -> str:
        """生成 IPv4 地址（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake:
            return self.fake.ipv4()
        else:
            return f"{random.randint(1, 255)}.{random.randint(0, 255)}.{random.randint(0, 255)}.{random.randint(1, 254)}"
    
    def _generate_ipv6(self) -> str:
        """生成 IPv6 地址（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake:
            return self.fake.ipv6()
        else:
            return "2001:0db8:85a3:0000:0000:8a2e:0370:7334"
    
    def _generate_mac(self) -> str:
        """生成 MAC 地址（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake:
            return self.fake.mac_address()
        else:
            return ":".join([f"{random.randint(0, 255):02x}" for _ in range(6)])
    
    # ==================== 账号相关 ====================
    
    def _generate_username(self) -> str:
        """生成用户名（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake_en:
            return self.fake_en.user_name()
        else:
            return f"user{random.randint(1000, 9999)}"
    
    def _generate_password(self, length: int) -> str:
        """生成密码（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake_en:
            return self.fake_en.password(length=length, special_chars=True, digits=True, upper_case=True, lower_case=True)
        else:
            chars = string.ascii_letters + string.digits + "!@#$%^&*"
            return "".join(random.choices(chars, k=length))
    
    # ==================== 其他 ====================
    
    def _generate_color(self) -> str:
        """生成颜色（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake:
            return self.fake.hex_color()
        else:
            return f"#{random.randint(0, 0xFFFFFF):06x}"
    
    def _generate_timestamp(self) -> int:
        """生成时间戳"""
        return int(datetime.now().timestamp())
    
    def _generate_sentence(self, locale: str) -> str:
        """生成句子（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake_zh:
            if locale.upper() == "CN":
                return self.fake_zh.sentence()
            else:
                return self.fake_zh.sentence()
        else:
            return "这是一个测试句子。"
    
    def _generate_paragraph(self, locale: str) -> str:
        """生成段落（优先使用 Faker）"""
        if FAKER_AVAILABLE and self.fake_zh:
            if locale.upper() == "CN":
                return self.fake_zh.paragraph()
            else:
                return self.fake_zh.paragraph()
        else:
            return "这是一个测试段落。包含多个句子。用于测试目的。"

