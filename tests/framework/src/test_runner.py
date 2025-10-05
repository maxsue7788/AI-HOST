# 测试运行器
"""
MultimodalMind 测试运行器

提供统一的测试执行框架：
- 并行测试执行
- 测试报告生成
- 覆盖率分析
- CI/CD集成
"""

import unittest
import pytest
import coverage
import time
from typing import Any, Dict, List, Optional, Union
from pathlib import Path
import subprocess
import json
import xml.etree.ElementTree as ET


class TestRunner:
    """测试运行器"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化测试运行器

        Args:
            config: 测试配置
        """
        self.config = config or {}
        self.test_results = {}
        self.coverage_data = None

    def run_tests(self, test_pattern: str = "tests/",
                  parallel: bool = True, workers: int = 4,
                  coverage_enabled: bool = True) -> Dict[str, Any]:
        """
        运行测试

        Args:
            test_pattern: 测试模式
            parallel: 是否并行执行
            workers: 工作进程数
            coverage_enabled: 是否启用覆盖率

        Returns:
            测试结果
        """
        start_time = time.time()

        # 构建pytest命令
        cmd = ["python", "-m", "pytest", test_pattern, "-v"]

        if parallel and workers > 1:
            cmd.extend(["-n", str(workers)])

        if coverage_enabled:
            cmd.extend([
                "--cov=src",
                "--cov-report=term-missing",
                "--cov-report=html:htmlcov",
                "--cov-report=json:coverage.json"
            ])

        # 添加其他配置
        if self.config.get("fail_fast", False):
            cmd.append("--tb=short")
        else:
            cmd.append("--tb=long")

        # 执行测试
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, cwd=".")

            # 解析结果
            test_results = self._parse_pytest_output(result.stdout, result.stderr)

            # 如果启用了覆盖率，读取覆盖率数据
            if coverage_enabled:
                coverage_data = self._read_coverage_data()

            execution_time = time.time() - start_time

            return {
                "success": result.returncode == 0,
                "return_code": result.returncode,
                "execution_time": execution_time,
                "test_results": test_results,
                "coverage": coverage_data,
                "stdout": result.stdout,
                "stderr": result.stderr
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "execution_time": time.time() - start_time
            }

    def run_module_tests(self, module_name: str) -> Dict[str, Any]:
        """
        运行特定模块的测试

        Args:
            module_name: 模块名称

        Returns:
            测试结果
        """
        test_path = f"{module_name}/tests"
        return self.run_tests(test_path, parallel=False, coverage_enabled=False)

    def run_integration_tests(self, test_pattern: str = "tests/integration") -> Dict[str, Any]:
        """
        运行集成测试

        Args:
            test_pattern: 测试模式

        Returns:
            集成测试结果
        """
        return self.run_tests(test_pattern, parallel=False, coverage_enabled=True)

    def run_performance_tests(self, test_pattern: str = "tests/performance") -> Dict[str, Any]:
        """
        运行性能测试

        Args:
            test_pattern: 测试模式

        Returns:
            性能测试结果
        """
        return self.run_tests(test_pattern, parallel=False, coverage_enabled=False)

    def _parse_pytest_output(self, stdout: str, stderr: str) -> Dict[str, Any]:
        """解析pytest输出"""
        results = {
            "passed": 0,
            "failed": 0,
            "errors": 0,
            "skipped": 0,
            "total": 0,
            "test_cases": []
        }

        # 简化的解析逻辑
        lines = stdout.split('\n')
        for line in lines:
            if line.startswith('='):
                continue
            if 'PASSED' in line or 'FAILED' in line or 'ERROR' in line or 'SKIPPED' in line:
                # 这里应该有更复杂的解析逻辑
                # 暂时返回基本统计
                pass

        # 从最后几行提取总结信息
        summary_lines = [line for line in lines[-10:] if any(keyword in line for keyword in
                                                          ['passed', 'failed', 'error', 'skipped'])]

        # 简化的总结解析
        results["total"] = len([line for line in lines if line.strip().startswith(('test_', 'def test'))])

        return results

    def _read_coverage_data(self) -> Optional[Dict[str, Any]]:
        """读取覆盖率数据"""
        try:
            coverage_file = Path("coverage.json")
            if coverage_file.exists():
                with open(coverage_file, 'r') as f:
                    return json.load(f)
        except Exception:
            pass
        return None

    def generate_report(self, results: Dict[str, Any], format: str = "html",
                       output_path: str = "test_reports") -> str:
        """
        生成测试报告

        Args:
            results: 测试结果
            format: 报告格式 (html/json/xml)
            output_path: 输出路径

        Returns:
            报告文件路径
        """
        Path(output_path).mkdir(parents=True, exist_ok=True)

        if format == "html":
            return self._generate_html_report(results, output_path)
        elif format == "json":
            return self._generate_json_report(results, output_path)
        elif format == "xml":
            return self._generate_xml_report(results, output_path)
        else:
            raise ValueError(f"Unsupported report format: {format}")

    def _generate_html_report(self, results: Dict[str, Any], output_path: str) -> str:
        """生成HTML报告"""
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>MultimodalMind Test Report</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 40px; }}
                .summary {{ background: #f0f0f0; padding: 20px; border-radius: 5px; }}
                .success {{ color: green; }}
                .failure {{ color: red; }}
                table {{ border-collapse: collapse; width: 100%; }}
                th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
                th {{ background-color: #f2f2f2; }}
            </style>
        </head>
        <body>
            <h1>MultimodalMind Test Report</h1>
            <div class="summary">
                <h2>Summary</h2>
                <p>Status: <span class="{'success' if results.get('success') else 'failure'}">
                    {'PASSED' if results.get('success') else 'FAILED'}</span></p>
                <p>Execution Time: {results.get('execution_time', 0):.2f}s</p>
                <p>Tests Run: {results.get('test_results', {}).get('total', 0)}</p>
            </div>

            <h2>Test Results</h2>
            <table>
                <tr>
                    <th>Metric</th>
                    <th>Value</th>
                </tr>
                <tr>
                    <td>Passed</td>
                    <td>{results.get('test_results', {}).get('passed', 0)}</td>
                </tr>
                <tr>
                    <td>Failed</td>
                    <td>{results.get('test_results', {}).get('failed', 0)}</td>
                </tr>
                <tr>
                    <td>Errors</td>
                    <td>{results.get('test_results', {}).get('errors', 0)}</td>
                </tr>
                <tr>
                    <td>Skipped</td>
                    <td>{results.get('test_results', {}).get('skipped', 0)}</td>
                </tr>
            </table>

            <h2>Coverage</h2>
            <pre>{json.dumps(results.get('coverage', {}), indent=2)}</pre>
        </body>
        </html>
        """

        report_path = Path(output_path) / "test_report.html"
        with open(report_path, 'w') as f:
            f.write(html_content)

        return str(report_path)

    def _generate_json_report(self, results: Dict[str, Any], output_path: str) -> str:
        """生成JSON报告"""
        report_path = Path(output_path) / "test_report.json"
        with open(report_path, 'w') as f:
            json.dump(results, f, indent=2, default=str)

        return str(report_path)

    def _generate_xml_report(self, results: Dict[str, Any], output_path: str) -> str:
        """生成XML报告"""
        root = ET.Element("testsuite")
        root.set("name", "MultimodalMind")
        root.set("tests", str(results.get('test_results', {}).get('total', 0)))
        root.set("time", str(results.get('execution_time', 0)))

        tree = ET.ElementTree(root)
        report_path = Path(output_path) / "test_report.xml"
        tree.write(report_path, encoding="unicode", xml_declaration=True)

        return str(report_path)


class TestConfig:
    """测试配置"""

    def __init__(self, config_file: Optional[str] = None):
        """
        初始化测试配置

        Args:
            config_file: 配置文件路径
        """
        self.config = self._load_config(config_file)

    def _load_config(self, config_file: Optional[str]) -> Dict[str, Any]:
        """加载配置"""
        if config_file and Path(config_file).exists():
            try:
                import yaml
                with open(config_file, 'r') as f:
                    return yaml.safe_load(f)
            except Exception:
                pass

        # 默认配置
        return {
            "execution": {
                "parallel": True,
                "workers": 4,
                "timeout": 300,
                "fail_fast": False
            },
            "coverage": {
                "enabled": True,
                "min_coverage": 80.0
            },
            "reporting": {
                "formats": ["html", "json"],
                "output_dir": "test_reports"
            }
        }

    def get(self, key: str, default: Any = None) -> Any:
        """获取配置值"""
        keys = key.split('.')
        value = self.config

        for k in keys:
            if isinstance(value, dict):
                value = value.get(k, default)
            else:
                return default

        return value


# 便捷函数
def run_all_tests(config_file: Optional[str] = None) -> Dict[str, Any]:
    """
    运行所有测试

    Args:
        config_file: 配置文件路径

    Returns:
        测试结果
    """
    config = TestConfig(config_file)
    runner = TestRunner(config.config)

    return runner.run_tests(
        parallel=config.get("execution.parallel", True),
        workers=config.get("execution.workers", 4),
        coverage_enabled=config.get("coverage.enabled", True)
    )


def run_module_tests(module_name: str) -> Dict[str, Any]:
    """
    运行模块测试

    Args:
        module_name: 模块名称

    Returns:
        测试结果
    """
    runner = TestRunner()
    return runner.run_module_tests(module_name)



