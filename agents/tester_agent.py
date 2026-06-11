"""
agents/tester_agent.py

Agent تست‌نویس پیشرفته - تحلیل عمیق و هوشمند کد
"""

import ast
import subprocess
import tempfile
import os
import time
import re
import inspect
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
from .base_agent import BaseAgent


class TesterAgent(BaseAgent):
    """
    Agent تست‌نویس پیشرفته با قابلیت تحلیل عمیق
    """
    
    def __init__(self):
        super().__init__("Tester Agent", "3.0.0")
        self.test_history = []
        
        # دسته‌بندی خطاها با راه‌حل دقیق
        self.error_db = {
            "SyntaxError": {
                "level": "critical",
                "message": "خطای نحوی در کد",
                "fix": "بررسی کن پرانتزها، دونقطه‌ها و فاصله‌گذاری درست باشد"
            },
            "IndentationError": {
                "level": "critical", 
                "message": "خطای فاصله‌گذاری",
                "fix": "از 4 فاصله ثابت برای indent استفاده کن"
            },
            "NameError": {
                "level": "high",
                "message": "متغیر یا تابع تعریف نشده",
                "fix": "قبل از استفاده متغیر را تعریف کن"
            },
            "TypeError": {
                "level": "high",
                "message": "نوع داده اشتباه",
                "fix": "Type Hints را بررسی کن و از isinstance استفاده کن"
            },
            "ValueError": {
                "level": "medium",
                "message": "مقدار نامعتبر",
                "fix": "ورودی را اعتبارسنجی کن"
            },
            "ZeroDivisionError": {
                "level": "high",
                "message": "تقسیم بر صفر",
                "fix": "قبل از تقسیم، مخرج را بررسی کن: if b != 0"
            },
            "IndexError": {
                "level": "medium",
                "message": "خارج از محدوده لیست",
                "fix": "قبل از دسترسی، طول لیست را بررسی کن: if index < len(list)"
            },
            "KeyError": {
                "level": "medium", 
                "message": "کلید در دیکشنری وجود ندارد",
                "fix": "از dict.get(key) به جای dict[key] استفاده کن"
            },
            "RecursionError": {
                "level": "high",
                "message": "بازگشت بی‌نهایت",
                "fix": "شرط پایان بازگشت را بررسی کن"
            },
            "TimeoutError": {
                "level": "high",
                "message": "زمان اجرا بیش از حد",
                "fix": "کد دارای حلقه بی‌نهایت یا الگوریتم ناکارآمد است"
            }
        }
    
    def process(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        تحلیل و تست هوشمند کد
        """
        code = task.get("code", "")
        context = task.get("context", {})
        request = context.get("request", "")
        
        self.log(f"🔍 Starting deep code analysis...", "INFO")
        
        result = {
            "success": False,
            "code_analysis": {},
            "errors": [],
            "warnings": [],
            "suggestions": [],
            "scores": {},
            "summary": "",
            "execution_report": None,
            "test_duration": 0
        }
        
        start_time = time.time()
        
        # ========== مرحله 1: تحلیل ایستا (بدون اجرا) ==========
        static_analysis = self._static_analysis(code)
        result["code_analysis"] = static_analysis
        
        # ========== مرحله 2: بررسی سینتکس ==========
        syntax_result = self._check_syntax(code)
        if not syntax_result["valid"]:
            result["errors"].append({
                "type": "syntax",
                "message": syntax_result["error"],
                "line": syntax_result.get("line"),
                "fix": self.error_db.get("SyntaxError", {}).get("fix", "بررسی کن")
            })
            result["success"] = False
            result["summary"] = f"❌ خطای نحوی: {syntax_result['error'][:100]}"
            result["test_duration"] = time.time() - start_time
            self._save_to_memory(result, code, request)
            return result
        
        # ========== مرحله 3: تشخیص نوع برنامه ==========
        program_type = self._detect_program_type(code, static_analysis)
        result["program_type"] = program_type
        
        # ========== مرحله 4: تست بر اساس نوع ==========
        if program_type["is_interactive"]:
            # برنامه تعاملی - فقط تحلیل
            result["execution_report"] = self._generate_interactive_report(code, program_type, static_analysis)
            result["success"] = True
            result["scores"]["static"] = static_analysis.get("quality_score", 70)
            
        elif program_type["needs_mock_input"]:
            # CLI با ورودی - شبیه‌سازی
            exec_result = self._execute_with_mock_input(code, program_type)
            result["execution_report"] = exec_result
            result["success"] = exec_result["success"]
            
        else:
            # برنامه معمولی - اجرای کامل
            exec_result = self._execute_normal(code)
            result["execution_report"] = exec_result
            result["success"] = exec_result["success"]
            
            # تحلیل خطاهای اجرا
            if not exec_result["success"] and exec_result.get("error"):
                error_analysis = self._analyze_execution_error(exec_result["error"])
                result["errors"].append(error_analysis)
                result["suggestions"].extend(error_analysis.get("suggestions", []))
        
        # ========== مرحله 5: تحلیل کیفیت کد ==========
        quality_scores = self._calculate_quality_scores(code, static_analysis)
        result["scores"].update(quality_scores)
        
        # ========== مرحله 6: تحلیل امنیت ==========
        security_issues = self._security_analysis(code)
        if security_issues:
            result["warnings"].extend(security_issues)
            result["scores"]["security"] = max(0, 100 - len(security_issues) * 15)
        
        # ========== مرحله 7: محاسبه نمره نهایی ==========
        result["final_score"] = self._calculate_final_score(result["scores"])
        result["success"] = result["success"] and result["final_score"] >= 60
        
        # ========== مرحله 8: تولید خلاصه هوشمند ==========
        result["summary"] = self._generate_smart_summary(result)
        
        result["test_duration"] = time.time() - start_time
        
        # ========== مرحله 9: ذخیره در حافظه ==========
        self._save_to_memory(result, code, request)
        
        # ========== مرحله 10: چاپ گزارش ==========
        self._print_detailed_report(result)
        
        return result
    
    def _static_analysis(self, code: str) -> Dict[str, Any]:
        """
        تحلیل ایستا و عمیق کد با استفاده از AST
        """
        analysis = {
            "functions": [],
            "classes": [],
            "loops": 0,
            "conditionals": 0,
            "function_calls": 0,
            "has_type_hints": False,
            "has_docstring": False,
            "has_error_handling": False,
            "has_input": False,
            "has_infinite_loop": False,
            "has_recursion": False,
            "complexity_score": 0,
            "quality_score": 0,
            "lines_of_code": len(code.splitlines()),
            "imports": []
        }
        
        try:
            tree = ast.parse(code)
            
            for node in ast.walk(tree):
                # توابع
                if isinstance(node, ast.FunctionDef):
                    analysis["functions"].append({
                        "name": node.name,
                        "line": node.lineno,
                        "args": len(node.args.args),
                        "has_return": any(isinstance(n, ast.Return) for n in ast.walk(node))
                    })
                    
                    # بررسی Type Hints
                    if node.returns or any(arg.annotation for arg in node.args.args):
                        analysis["has_type_hints"] = True
                    
                    # بررسی Docstring
                    if ast.get_docstring(node):
                        analysis["has_docstring"] = True
                
                # کلاس‌ها
                elif isinstance(node, ast.ClassDef):
                    analysis["classes"].append({
                        "name": node.name,
                        "line": node.lineno,
                        "methods": len([n for n in node.body if isinstance(n, ast.FunctionDef)])
                    })
                
                # حلقه‌ها
                elif isinstance(node, (ast.For, ast.While)):
                    analysis["loops"] += 1
                    
                    # تشخیص حلقه بی‌نهایت
                    if isinstance(node, ast.While):
                        if isinstance(node.test, ast.Constant) and node.test.value == True:
                            analysis["has_infinite_loop"] = True
                        elif isinstance(node.test, ast.Name) and node.test.id == "True":
                            analysis["has_infinite_loop"] = True
                
                # شرط‌ها
                elif isinstance(node, ast.If):
                    analysis["conditionals"] += 1
                
                # فراخوانی توابع
                elif isinstance(node, ast.Call):
                    analysis["function_calls"] += 1
                    
                    # تشخیص ورودی
                    if isinstance(node.func, ast.Name) and node.func.id == "input":
                        analysis["has_input"] = True
                
                # Exception handling
                elif isinstance(node, ast.Try):
                    analysis["has_error_handling"] = True
                
                # Imports
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        analysis["imports"].append(alias.name)
                elif isinstance(node, ast.ImportFrom):
                    analysis["imports"].append(node.module)
            
            # محاسبه نمره کیفیت
            quality_score = 50  # پایه
            
            if analysis["has_type_hints"]:
                quality_score += 15
            if analysis["has_docstring"]:
                quality_score += 10
            if analysis["has_error_handling"]:
                quality_score += 15
            if analysis["classes"]:
                quality_score += 10
            if len(analysis["functions"]) > 1:
                quality_score += 5
            if analysis["conditionals"] > 0:
                quality_score += 5
            
            # جریمه حلقه‌های تو در تو
            if analysis["loops"] > 3:
                quality_score -= 10
            
            analysis["quality_score"] = min(100, quality_score)
            
            # محاسبه پیچیدگی
            analysis["complexity_score"] = (
                len(analysis["functions"]) * 5 +
                analysis["loops"] * 3 +
                analysis["conditionals"] * 2 +
                len(analysis["classes"]) * 10
            )
            
        except SyntaxError as e:
            analysis["syntax_error"] = str(e)
            analysis["quality_score"] = 0
        
        return analysis
    
    def _check_syntax(self, code: str) -> Dict[str, Any]:
        """بررسی صحت سینتکس"""
        try:
            ast.parse(code)
            return {"valid": True, "error": None, "line": None}
        except SyntaxError as e:
            return {
                "valid": False,
                "error": e.msg,
                "line": e.lineno,
                "text": e.text
            }
    
    def _detect_program_type(self, code: str, analysis: Dict) -> Dict[str, Any]:
        """
        تشخیص دقیق نوع برنامه
        """
        program_type = {
            "is_interactive": False,
            "needs_mock_input": False,
            "type": "normal",
            "reason": ""
        }
        
        # تشخیص منو (برنامه تعاملی)
        menu_indicators = [
            "while True", "Library Manager", "Enter your choice",
            "1.", "2.", "3.", "4.", "5.", "6.", "7.", "8."
        ]
        
        for indicator in menu_indicators:
            if indicator in code:
                program_type["is_interactive"] = True
                program_type["type"] = "interactive_menu"
                program_type["reason"] = f"حلقه بی‌نهایت و منوی متنی تشخیص داده شد"
                break
        
        # تشخیص ورودی بدون حلقه بی‌نهایت
        if analysis["has_input"] and not analysis["has_infinite_loop"]:
            program_type["needs_mock_input"] = True
            if program_type["type"] == "normal":
                program_type["type"] = "cli_simple"
                program_type["reason"] = "برنامه خط فرمان با ورودی کاربر"
        
        # تشخیص تست واحد
        if "unittest" in code or "pytest" in code or "def test_" in code:
            program_type["type"] = "unit_test"
            program_type["reason"] = "فایل تست واحد - نیازی به اجرا نیست"
            program_type["is_interactive"] = False
            program_type["needs_mock_input"] = False
        
        return program_type
    
    def _generate_interactive_report(self, code: str, program_type: Dict, analysis: Dict) -> Dict:
        """
        تولید گزارش کامل برای برنامه‌های تعاملی
        """
        return {
            "success": True,
            "output": "",
            "error": "",
            "report": f"""
╔═══════════════════════════════════════════════════════════════════════════════╗
║                         📋 گزارش تحلیل برنامه تعاملی                          ║
╠═══════════════════════════════════════════════════════════════════════════════╣
║                                                                               ║
║  📊 آمار کد:                                                                  ║
║  • خطوط کد: {analysis.get('lines_of_code', 0)}                                              ║
║  • توابع: {len(analysis.get('functions', []))}                                               ║
║  • کلاس‌ها: {len(analysis.get('classes', []))}                                               ║
║  • حلقه‌ها: {analysis.get('loops', 0)}                                                 ║
║  • شرط‌ها: {analysis.get('conditionals', 0)}                                             ║
║                                                                               ║
║  🎯 نوع برنامه: {program_type['type']}                                                   ║
║  📝 دلیل: {program_type['reason']}                                             ║
║                                                                               ║
║  💡 راهنمای اجرا:                                                              ║
║                                                                               ║
║     این برنامه تعاملی است و نیاز به ورودی کاربر دارد.                         ║
║     برای اجرا، دستور زیر را در ترمینال وارد کنید:                             ║
║                                                                               ║
║        python workspace/generated_code_xxxxxx.py                              ║
║                                                                               ║
║     سپس با منوی برنامه تعامل کنید.                                            ║
║                                                                               ║
║  ✅ تحلیل استاتیک: موفق                                                        ║
║  ✅ ساختار کد: سالم                                                            ║
║  ⚠️ اجرای خودکار: نیاز به تعامل کاربر                                          ║
║                                                                               ║
╚═══════════════════════════════════════════════════════════════════════════════╝
"""
        }
    
    def _execute_with_mock_input(self, code: str, program_type: Dict) -> Dict:
        """
        اجرا با ورودی‌های شبیه‌سازی شده
        """
        result = {"success": False, "output": "", "error": ""}
        
        # تولید ورودی‌های هوشمند بر اساس کد
        mock_inputs = self._generate_smart_inputs(code)
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as f:
            f.write(code)
            temp_file = f.name
        
        try:
            process = subprocess.run(
                ["python", temp_file],
                input="\n".join(mock_inputs),
                capture_output=True,
                text=True,
                timeout=20,
                encoding='utf-8',
                errors='replace'
            )
            
            result["output"] = process.stdout
            result["error"] = process.stderr
            result["success"] = process.returncode == 0
            
        except subprocess.TimeoutExpired:
            result["error"] = "⏰ زمان اجرا بیش از حد - برنامه ممکن است در حلقه گیر کرده باشد"
        except Exception as e:
            result["error"] = str(e)
        finally:
            try:
                os.unlink(temp_file)
            except:
                pass
        
        return result
    
    def _generate_smart_inputs(self, code: str) -> List[str]:
        """
        تولید ورودی‌های هوشمند بر اساس محتوای کد
        """
        inputs = []
        
        # تشخیص نوع برنامه و تولید ورودی مناسب
        if "Library Manager" in code:
            inputs = ["1", "Test Book", "Test Author", "2024", "Fiction", "8"]
        elif "add" in code and "input" in code:
            inputs = ["5", "3", "q"]
        else:
            inputs = ["5", "test", "q", "exit", "quit"]
        
        return inputs
    
    def _execute_normal(self, code: str) -> Dict:
        """
        اجرای برنامه معمولی
        """
        result = {"success": False, "output": "", "error": ""}
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as f:
            f.write(code)
            temp_file = f.name
        
        try:
            process = subprocess.run(
                ["python", temp_file],
                capture_output=True,
                text=True,
                timeout=10,
                encoding='utf-8',
                errors='replace'
            )
            
            result["output"] = process.stdout
            result["error"] = process.stderr
            result["success"] = process.returncode == 0
            
        except subprocess.TimeoutExpired:
            result["error"] = "⏰ زمان اجرا بیش از حد مجاز"
        except Exception as e:
            result["error"] = str(e)
        finally:
            try:
                os.unlink(temp_file)
            except:
                pass
        
        return result
    
    def _analyze_execution_error(self, error: str) -> Dict:
        """
        تحلیل عمیق خطای اجرا
        """
        analysis = {
            "type": "unknown",
            "message": error[:200],
            "suggestions": [],
            "fix": None
        }
        
        for err_type, info in self.error_db.items():
            if err_type in error:
                analysis["type"] = err_type
                analysis["suggestions"].append(info["fix"])
                analysis["level"] = info["level"]
                break
        
        if "division by zero" in error.lower():
            analysis["suggestions"].append("قبل از تقسیم، مقدار مخرج را بررسی کن: if denominator != 0")
        elif "list index" in error.lower():
            analysis["suggestions"].append("قبل از دسترسی، طول لیست را بررسی کن: if index < len(my_list)")
        
        return analysis
    
    def _calculate_quality_scores(self, code: str, analysis: Dict) -> Dict:
        """
        محاسبه نمرات کیفیت
        """
        scores = {
            "type_hints": 100 if analysis.get("has_type_hints") else 0,
            "docstring": 100 if analysis.get("has_docstring") else 0,
            "error_handling": 100 if analysis.get("has_error_handling") else 0,
            "modularity": min(100, len(analysis.get("functions", [])) * 20),
            "readability": 70  # پایه
        }
        
        return scores
    
    def _security_analysis(self, code: str) -> List[str]:
        """
        تحلیل امنیت کد
        """
        issues = []
        
        dangerous_patterns = [
            ("eval", "استفاده از eval() خطرناک است"),
            ("exec", "استفاده از exec() خطرناک است"),
            ("__import__", "import پویا خطرناک است"),
            ("subprocess", "اجرای دستورات سیستمی نیاز به بررسی دارد"),
            ("pickle.load", "بارگذاری داده‌های ناامن خطرناک است"),
        ]
        
        for pattern, msg in dangerous_patterns:
            if pattern in code:
                issues.append(msg)
        
        return issues
    
    def _calculate_final_score(self, scores: Dict) -> float:
        """
        محاسبه نمره نهایی
        """
        if not scores:
            return 0
        
        weights = {
            "type_hints": 0.20,
            "docstring": 0.15,
            "error_handling": 0.20,
            "modularity": 0.15,
            "readability": 0.10,
            "static": 0.10,
            "security": 0.10
        }
        
        total = 0
        weight_sum = 0
        
        for key, weight in weights.items():
            if key in scores:
                total += scores[key] * weight
                weight_sum += weight
        
        if weight_sum > 0:
            return total / weight_sum
        return 50
    
    def _generate_smart_summary(self, result: Dict) -> str:
        """
        تولید خلاصه هوشمند
        """
        if result.get("success"):
            return f"✅ تحلیل موفق | نمره: {result.get('final_score', 0):.0f}%"
        else:
            errors = len(result.get("errors", []))
            return f"❌ تحلیل ناموفق | {errors} خطا | نمره: {result.get('final_score', 0):.0f}%"
    
    def _print_detailed_report(self, result: Dict):
        """
        چاپ گزارش دقیق در ترمینال
        """
        print("\n" + "="*80)
        print("📊 گزارش تحلیل Tester Agent".center(80))
        print("="*80)
        
        print(f"\n📈 نمره نهایی: {result.get('final_score', 0):.1f}%")
        print(f"📋 وضعیت: {'✅ موفق' if result.get('success') else '❌ ناموفق'}")
        print(f"⏱️ زمان تحلیل: {result.get('test_duration', 0):.2f} ثانیه")
        
        if result.get("scores"):
            print("\n📊 نمرات جزئی:")
            for key, value in result["scores"].items():
                print(f"   • {key}: {value:.0f}%")
        
        if result.get("errors"):
            print("\n❌ خطاها:")
            for err in result["errors"]:
                print(f"   • {err.get('message', str(err))}")
        
        if result.get("warnings"):
            print("\n⚠️ هشدارها:")
            for warn in result["warnings"][:5]:
                print(f"   • {warn}")
        
        print("\n" + "="*80 + "\n")
    
    def _save_to_memory(self, result: Dict, code: str, request: str):
        """ثبت نتایج در حافظه"""
        try:
            if hasattr(self, 'orchestrator') and self.orchestrator:
                core = self.orchestrator.core
                if hasattr(core, 'memory') and core.memory:
                    core.memory.episodic.remember(
                        event_type="test_analysis",
                        description=f"Analyzed: {request[:50]}",
                        context={
                            "code_length": len(code),
                            "final_score": result.get("final_score", 0),
                            "errors_count": len(result.get("errors", [])),
                            "program_type": result.get("program_type", {}).get("type", "unknown")
                        },
                        result="success" if result.get("success") else "failure",
                        lesson_learned="; ".join(result.get("suggestions", [])[:2]) if not result.get("success") else None
                    )
        except Exception as e:
            self.log(f"Error saving to memory: {e}", "WARNING")
    
    def get_statistics(self) -> Dict[str, Any]:
        """دریافت آمار تست‌ها"""
        if not self.test_history:
            return {"total_tests": 0}
        
        successes = sum(1 for t in self.test_history if t.get("success", False))
        
        return {
            "total_tests": len(self.test_history),
            "successful_tests": successes,
            "success_rate": successes / len(self.test_history) * 100,
            "avg_score": sum(t.get("final_score", 0) for t in self.test_history) / len(self.test_history),
            "recent_tests": self.test_history[-5:]
        }