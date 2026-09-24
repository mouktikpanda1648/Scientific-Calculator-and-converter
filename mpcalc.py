import ast
import operator
import math
import re
import statistics
import random

# --- CUSTOM ERROR HANDLING ---
class MathError(Exception):
    """Custom exception to cleanly identify math domain and logic errors."""
    pass

# --- NEW: SMART PERCENTAGE TAG ---
class Percentage(float):
    """A special float subclass to identify un-operated percentages for A + B% logic."""
    pass


class MathEngine:
    def __init__(self, is_degrees=True):
        # Instance memory and state
        self.memory = 0
        self.history = []
        self.is_degrees = is_degrees  # Toggles between Degrees and Radians
        self.MAX_RECURSION_DEPTH = 100
        self.MAX_RESULT_BIT_LENGTH = 3322  # ~1000 decimal digits (2**3322 ~ 10**1000)
        self.MAX_EXPR_LENGTH = 200

        # Configurable Operator and Function Dictionaries
        self.OPERATORS = {
            ast.Add: operator.add,
            ast.Sub: operator.sub,
            ast.Mult: operator.mul,
            ast.Div: operator.truediv,
            ast.Pow: self._safe_pow,      
            ast.USub: operator.neg
        }

        self.FUNCTIONS = {
            'sin': self._safe_sin,
            'cos': self._safe_cos,
            'tan': self._safe_tan,
            'asin': self._safe_asin,
            'acos': self._safe_acos,
            'atan': self._safe_atan,
            'sec': self._safe_sec,
            'csc': self._safe_csc,
            'cosec': self._safe_csc,  
            'cot': self._safe_cot,
            'asec': self._safe_asec,
            'acsc': self._safe_acsc,
            'acot': self._safe_acot,
            'sqrt': self._safe_sqrt,      
            'log': self._safe_log,
            'ln': self._safe_ln,
            'facto': self._safe_factorial,  
            'exp': self._safe_exp,
            'cbrt': self._safe_cbrt,
            'abs': self._safe_abs,   
            'mod': self._safe_mod,
            'apx': self._safe_apx,
            'sgn': self._safe_sgn,
            'floor': self._safe_floor,
            'percent': self._safe_percent,
            '_lockpct': self._safe_lockpct,
            'P': self._safe_P,
            'C': self._safe_C,
            'disc': self._safe_disc,
            'root': self._safe_root,
            'avg': self._safe_avg,
            'med': self._safe_med,
            'mode': self._safe_mode,
            'count': self._safe_count,
            'min': self._safe_min,
            'max': self._safe_max,
            'sum': self._safe_sum,
            'prdct': self._safe_prdct,
            'APn': self._safe_APn,
            'APs': self._safe_APs,
            'GPn': self._safe_GPn,
            'GPs': self._safe_GPs,
            'random': self._safe_random,
            'nrt': self._safe_nrt,
            'ceil': self._safe_ceil,
            'log2': self._safe_log2,
            'gcd': self._safe_gcd,
            'lcm': self._safe_lcm,
            'sigmoid': self._safe_sigmoid,
            'relu': self._safe_relu,
            'sinh': self._safe_sinh,
            'cosh': self._safe_cosh,
            'tanh': self._safe_tanh,
            'asinh': self._safe_asinh,
            'acosh': self._safe_acosh,
            'atanh': self._safe_atanh,
            'gamma': self._safe_gamma,
            'erf': self._safe_erf,
        }

        self.CONSTANTS = {
            'pi': math.pi,
            'e': math.e
        }

    # --- SIZE / SECURITY GUARDRAILS ---
    def _check_size(self, value):
        if isinstance(value, int) and abs(value).bit_length() > self.MAX_RESULT_BIT_LENGTH:
            raise MathError("Result too large to display")
        return value

    # --- SECURITY & DOMAIN GUARDRAILS ---
    def _safe_pow(self, base, exp):
        if abs(exp) > 10000:
            raise MathError("Exponent too large")
        if base < 0 and exp % 1 != 0:
            raise MathError("Complex numbers not supported")

        if base != 0 and exp > 0:
            try:
                estimated_digits = abs(exp) * math.log10(abs(base))
            except ValueError:
                estimated_digits = 0
            if estimated_digits > 1000:
                raise MathError("Result too large to display")

        return operator.pow(base, exp)

    def _safe_factorial(self, n):
        if n < 0 or n % 1 != 0:
            raise MathError("Factorial requires a positive integer")
        if n > 1000:
            raise MathError("Factorial input too large")
        return math.factorial(int(n))

    def _safe_sqrt(self, n):
        if n < 0:
            raise MathError("Cannot square root a negative number")
        return math.sqrt(n)

    def _safe_sin(self, n):
        if self.is_degrees:
            n = math.radians(n)
        return math.sin(n)

    def _safe_cos(self, n):
        if self.is_degrees:
            n = math.radians(n)
        return math.cos(n)

    def _safe_tan(self, n):
        if self.is_degrees:
            n = math.radians(n)
        if abs(n % math.pi - math.pi / 2) < 1e-10:
            raise MathError("Tangent undefined at this angle")
        return math.tan(n)

    # --- INVERSE TRIGONOMETRY ---
    def _safe_asin(self, n):
        if not -1 <= n <= 1: raise MathError("Domain error for arcsin")
        res = math.asin(n)
        return math.degrees(res) if self.is_degrees else res

    def _safe_acos(self, n):
        if not -1 <= n <= 1: raise MathError("Domain error for arccos")
        res = math.acos(n)
        return math.degrees(res) if self.is_degrees else res

    def _safe_atan(self, n):
        res = math.atan(n)
        return math.degrees(res) if self.is_degrees else res

    # --- RECIPROCAL TRIGONOMETRY ---
    def _safe_sec(self, n):
        rad = math.radians(n) if self.is_degrees else n
        if abs(rad % math.pi - math.pi / 2) < 1e-10:
            raise MathError("Secant undefined at this angle")
        return 1 / math.cos(rad)

    def _safe_csc(self, n):
        rad = math.radians(n) if self.is_degrees else n
        if abs(rad % math.pi) < 1e-10:
            raise MathError("Cosecant undefined at this angle")
        return 1 / math.sin(rad)

    def _safe_cot(self, n):
        rad = math.radians(n) if self.is_degrees else n
        if abs(rad % math.pi) < 1e-10:
            raise MathError("Cotangent undefined at this angle")
        return 1 / math.tan(rad)

    # --- INVERSE RECIPROCAL TRIGONOMETRY ---
    def _safe_asec(self, n):
        if -1 < n < 1: raise MathError("Domain error for arcsec")
        res = math.acos(1 / n)
        return math.degrees(res) if self.is_degrees else res

    def _safe_acsc(self, n):
        if -1 < n < 1: raise MathError("Domain error for arccsc")
        res = math.asin(1 / n)
        return math.degrees(res) if self.is_degrees else res

    def _safe_acot(self, n):
        res = math.pi / 2 - math.atan(n)
        return math.degrees(res) if self.is_degrees else res
    
    def _safe_log(self, *args):
        if len(args) not in (1, 2):
            raise MathError("log() takes 1 or 2 arguments")

        val = args[0]
        if val <= 0:
            raise MathError("Logarithm undefined for zero or negatives")

        if len(args) == 1:
            return math.log10(val)
        else:
            base = args[1]
            if base <= 0 or base == 1:
                raise MathError("Invalid logarithm base")
            return math.log(val, base)

    def _safe_ln(self, val):
        if val <= 0:
            raise MathError("Natural logarithm undefined for zero or negatives")
        return math.log(val)

    # --- BASIC UTILITIES ---
    def _safe_exp(self, s):
        if s > 709: raise MathError("Exponent too large for exp()")
        return math.exp(s)

    def _safe_cbrt(self, s):
        return math.copysign(abs(s)**(1/3), s)

    def _safe_abs(self, s): 
        return abs(s)
        
    def _safe_mod(self, a, b):
        if b == 0: raise MathError("Modulo by zero")
        return a % b

    def _safe_apx(self, s): return round(s)
    def _safe_sgn(self, s): return 0 if s == 0 else (1 if s > 0 else -1)
    def _safe_floor(self, s): return math.floor(s)
    
    def _safe_percent(self, s): 
        return Percentage(s / 100.0)

    def _safe_lockpct(self, s):
        """Same value as percent(), but returns a plain float instead of
        a Percentage. Used for percent terms the user has explicitly
        wrapped in their own parentheses (e.g. '(10%)'), which signals
        "evaluate this in isolation" rather than "smart" A+B% logic.
        """
        return s / 100.0

    # --- PERMUTATIONS & COMBINATIONS ---
    def _safe_P(self, n, r):
        if n < 0 or r < 0 or r > n or n % 1 != 0 or r % 1 != 0: 
            raise MathError("Permutations require positive integers where n >= r")
        return math.perm(int(n), int(r))

    def _safe_C(self, n, r):
        if n < 0 or r < 0 or r > n or n % 1 != 0 or r % 1 != 0: 
            raise MathError("Combinations require positive integers where n >= r")
        return math.comb(int(n), int(r))

    # --- QUADRATIC EQUATIONS ---
    def _safe_disc(self, a, b, c): 
        return (b**2) - (4*a*c)

    def _safe_root(self, a, b, c, d):
        if a == 0: raise MathError("Not a quadratic equation (a=0)")
        disc = (b**2) - (4*a*c)
        if disc < 0: raise MathError("Roots are complex/imaginary")
        if d == 1: return (-b + math.sqrt(disc)) / (2*a)
        elif d == 0: return (-b - math.sqrt(disc)) / (2*a)
        else: raise MathError("d must be 1 (for +) or 0 (for -)")

    # --- LIST OPERATIONS (STATISTICS) ---
    def _safe_avg(self, *args):
        if not args: raise MathError("avg() requires arguments")
        return sum(args) / len(args)

    def _safe_med(self, *args):
        if not args: raise MathError("med() requires arguments")
        return statistics.median(args)

    def _safe_mode(self, *args):
        if not args: raise MathError("mode() requires arguments")
        modes = statistics.multimode(args)
        if len(modes) > 1:
            raise MathError("No unique mode found")
        return modes[0]
    
    def _safe_count(self, *args): return len(args)
    
    def _safe_min(self, *args):
        if not args: raise MathError("min() requires arguments")
        return min(args)

    def _safe_max(self, *args):
        if not args: raise MathError("max() requires arguments")
        return max(args)

    def _safe_sum(self, *args): return sum(args)
    
    def _safe_prdct(self, *args):
        if not args: raise MathError("prdct() requires arguments")
        return math.prod(args)

    # --- PROGRESSIONS (AP / GP) ---
    def _safe_APn(self, a, d, n): return a + ((n - 1) * d)
    def _safe_APs(self, a, d, n): return (n / 2) * ((2 * a) + ((n - 1) * d))
    
    def _safe_GPn(self, a, r, n):
        if n > 1000: raise MathError("n too large for GP")
        return a * (r ** (n - 1))
        
    def _safe_GPs(self, a, r, n):
        if n < 0:
            if abs(r) >= 1: raise MathError("Infinite GP sum requires |r| < 1")
            return a / (1 - r)
        if r == 1: return a * n
        if n > 1000: raise MathError("n too large for GP sum")
        return a * (((r ** n) - 1) / (r - 1))

    # --- ADVANCED MATH ---
    def _safe_random(self, *args):
        if len(args) == 1:
            return random.randint(0, int(args[0]))
        elif len(args) == 2:
            u, v = int(args[0]), int(args[1])
            return random.randint(min(u, v), max(u, v))
        else:
            raise MathError("random() takes 1 or 2 arguments")

    def _safe_nrt(self, a, b):
        if a == 0: raise MathError("Zeroth root is undefined")
        if b < 0 and a % 2 == 0: raise MathError("Even root of a negative number is complex")
        if b < 0: return -(-b)**(1/a)
        return b ** (1/a)
    def _safe_ceil(self, s): return math.ceil(s)
    
    def _safe_log2(self, s): 
        if s <= 0: raise MathError("Logarithm undefined for zero or negatives")
        return math.log2(s)

    # --- COMPUTER SCIENCE & AI ---
    def _safe_gcd(self, *args):
        if any(isinstance(x, float) and x % 1 != 0 for x in args):
            raise MathError("GCD requires integers")
        return math.gcd(*[int(x) for x in args])

    def _safe_lcm(self, *args):
        if any(isinstance(x, float) and x % 1 != 0 for x in args):
            raise MathError("LCM requires integers")
        return math.lcm(*[int(x) for x in args])
    
    def _safe_sigmoid(self, x):
        if x < -700: return 0.0 
        if x > 700: return 1.0
        return 1 / (1 + math.exp(-x))

    def _safe_relu(self, x):
        return max(0.0, float(x))

    # --- CALCULUS & SPECIAL FUNCTIONS ---
    def _safe_sinh(self, x):
        if abs(x) > 700: raise MathError("Value too large for sinh")
        return math.sinh(x)

    def _safe_cosh(self, x):
        if abs(x) > 700: raise MathError("Value too large for cosh")
        return math.cosh(x)

    def _safe_tanh(self, x):
        return math.tanh(x)

    def _safe_asinh(self, x):
        return math.asinh(x)

    def _safe_acosh(self, x):
        if x < 1: raise MathError("Domain error for acosh (x >= 1)")
        return math.acosh(x)

    def _safe_atanh(self, x):
        if x <= -1 or x >= 1: raise MathError("Domain error for atanh (-1 < x < 1)")
        return math.atanh(x)

    def _safe_gamma(self, x):
        if x <= 0 and x % 1 == 0: 
            raise MathError("Gamma undefined for zero and negative integers")
        if x > 171: 
            raise MathError("Value too large for gamma function")
        return math.gamma(x)

    def _safe_erf(self, x):
        return math.erf(x)

    # --- THE SECURE PARSER ---
    def safe_eval(self, node, depth=0):
        if depth > self.MAX_RECURSION_DEPTH:
            raise MathError("Expression too complex")

        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise MathError("Only numbers are allowed")
            return node.value

        elif isinstance(node, ast.BinOp):
            left = self.safe_eval(node.left, depth + 1)
            right = self.safe_eval(node.right, depth + 1)

            if type(node.op) not in self.OPERATORS:
                raise MathError("Unsupported operator")

            # --- SMART PERCENTAGE LOGIC ---
            # Standard calculators treat A + B% as A + (A * B / 100)
            if type(right) is Percentage and isinstance(node.op, (ast.Add, ast.Sub)):
                right = left * right

            result = self.OPERATORS[type(node.op)](left, right)
            if isinstance(result, float):
                result = round(result, 14)
            result = int(result) if result % 1 == 0 else result
            return self._check_size(result)

        elif isinstance(node, ast.UnaryOp):
            num = self.safe_eval(node.operand, depth + 1)
            if type(node.op) not in self.OPERATORS:
                raise MathError("Unsupported operator")
            return self.OPERATORS[type(node.op)](num)

        elif isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name):
                raise MathError("Invalid function call structure")

            func_name = node.func.id
            if func_name not in self.FUNCTIONS:
                raise MathError(f"Unsupported function: {func_name}")

            args = [self.safe_eval(arg, depth + 1) for arg in node.args]

            try:
                result = self.FUNCTIONS[func_name](*args)
            except TypeError:
                raise MathError(f"Incorrect number of arguments for {func_name}()")
            except ValueError as e:
                raise MathError(f"Domain Error: {str(e)}")

            # IMPORTANT: Percentage is a float subclass used to tag "bare"
            # percentages (e.g. the 50% in "100+50%") so the BinOp handler
            # below can apply smart A+B% / A-B% logic. round()/int() on a
            # float subclass returns a plain float/int, which would silently
            # strip that tag before it's ever checked - so Percentage results
            # skip the generic normalization and are returned as-is.
            if type(result) is Percentage:
                return self._check_size(result)

            if isinstance(result, float):
                result = round(result, 14)
            result = int(result) if result % 1 == 0 else result
            return self._check_size(result)

        elif isinstance(node, ast.Name):
            var_name = node.id
            if var_name in self.CONSTANTS:
                return self.CONSTANTS[var_name]
            raise MathError(f"Unknown constant: {var_name}")

        raise MathError("Unsupported mathematical syntax")

    # --- STRING PRE-PROCESSING ---
    def _fix_factorials(self, expr):
        expr = re.sub(r'(\d+\.?\d*)!', r'facto(\1)', expr)

        while '!' in expr:
            excl_idx = expr.find('!')
            if excl_idx == 0:
                raise MathError("Misplaced factorial operator")

            prev_char = expr[excl_idx - 1]

            if prev_char == ')':
                open_parens = 0
                start_idx = -1
                for i in range(excl_idx - 1, -1, -1):
                    if expr[i] == ')':
                        open_parens += 1
                    elif expr[i] == '(':
                        open_parens -= 1
                    if open_parens == 0:
                        start_idx = i
                        break
                if start_idx == -1:
                    raise MathError("Unbalanced parentheses before factorial")

                func_start = start_idx
                while func_start > 0 and (expr[func_start - 1].isalnum() or expr[func_start - 1] == '_'):
                    func_start -= 1

                operand = expr[func_start:excl_idx]
                expr = expr[:func_start] + f"facto({operand})" + expr[excl_idx + 1:]

            elif prev_char.isalnum() or prev_char == '_':
                start_idx = excl_idx
                while start_idx > 0 and (expr[start_idx - 1].isalnum()
                                          or expr[start_idx - 1] in ('_', '.')):
                    start_idx -= 1
                operand = expr[start_idx:excl_idx]
                expr = expr[:start_idx] + f"facto({operand})" + expr[excl_idx + 1:]
            else:
                raise MathError("Misplaced factorial operator")

        return expr

    def _fix_percentages(self, expr):
        """Converts postfix '%' into percent(...) or _lockpct(...) calls.

        A bare percent (e.g. the 10% in '50+10%') becomes percent(...),
        tagged so smart A+B%/A-B% logic can kick in later. But if the
        user explicitly wraps the percent term in its OWN parentheses
        with nothing else inside them - e.g. '50+(10%)' - that's a
        deliberate "evaluate this in isolation" signal, so it becomes
        _lockpct(...) instead: a plain literal (10/100 = 0.1) that
        smart logic won't touch, giving 50+(10%) = 50.1 rather than 55.
        """
        while '%' in expr:
            perc_idx = expr.find('%')
            if perc_idx == 0:
                raise MathError("Misplaced percentage operator")

            prev_char = expr[perc_idx - 1]

            if prev_char == ')':
                open_parens = 0
                start_idx = -1
                for i in range(perc_idx - 1, -1, -1):
                    if expr[i] == ')': open_parens += 1
                    elif expr[i] == '(': open_parens -= 1
                    if open_parens == 0:
                        start_idx = i
                        break
                if start_idx == -1:
                    raise MathError("Unbalanced parentheses before percentage")

                func_start = start_idx
                while func_start > 0 and (expr[func_start - 1].isalnum() or expr[func_start - 1] == '_'):
                    func_start -= 1

                operand = expr[func_start:perc_idx]

                # Locked check: is the operand+% sitting inside its own
                # dedicated pair of parens (nothing else inside them)?
                is_locked = (
                    func_start > 0 and expr[func_start - 1] == '('
                    and perc_idx + 1 < len(expr) and expr[perc_idx + 1] == ')'
                )
                func = '_lockpct' if is_locked else 'percent'
                expr = expr[:func_start] + f"{func}({operand})" + expr[perc_idx + 1:]

            elif prev_char.isalnum() or prev_char in ('_', '.'):
                start_idx = perc_idx
                while start_idx > 0 and (expr[start_idx - 1].isalnum() or expr[start_idx - 1] in ('_', '.')):
                    start_idx -= 1
                operand = expr[start_idx:perc_idx]

                is_locked = (
                    start_idx > 0 and expr[start_idx - 1] == '('
                    and perc_idx + 1 < len(expr) and expr[perc_idx + 1] == ')'
                )
                func = '_lockpct' if is_locked else 'percent'
                expr = expr[:start_idx] + f"{func}({operand})" + expr[perc_idx + 1:]
            else:
                raise MathError("Misplaced percentage operator")

        return expr

    def _add_implicit_multiplication(self, expr):
        expr = re.sub(r'(\d)(?![eE][-+]?\d)([a-zA-Z(])', r'\1*\2', expr)
        expr = re.sub(r'(\))([a-zA-Z0-9(])', r'\1*\2', expr)
        return expr

    def _preprocess_string(self, expr):
        if len(expr) > self.MAX_EXPR_LENGTH:
            raise MathError("Expression exceeds maximum length")

        if not expr.strip():
            raise MathError("Empty expression")
            
        # --- NEW: ABSOLUTE VALUE LOGIC ---
        # 1. Close unclosed pipes automatically (so "|x" acts like "|x|")
        if expr.count('|') % 2 != 0:
            expr += '|'
            
        # 2. Iteratively convert innermost |...| pairs into abs(...) calls
        while '|' in expr:
            new_expr = re.sub(r'\|([^\|]+)\|', r'abs(\1)', expr)
            if new_expr == expr: 
                raise MathError("Invalid absolute value formatting")
            expr = new_expr

        # Then standard parentheses checks
        open_count = expr.count('(')
        close_count = expr.count(')')
        if open_count > close_count:
            expr += ')' * (open_count - close_count)
            
        expr = expr.replace('×', '*').replace('÷', '/').replace('^', '**').replace('π', 'pi')

        expr = re.sub(r'√\s*(-?\d+\.?\d*)', r'sqrt(\1)', expr)
        expr = expr.replace('√', 'sqrt')
        expr = re.sub(r'∛\s*(-?\d+\.?\d*)', r'cbrt(\1)', expr)
        expr = expr.replace('∛', 'cbrt')
        
        expr = self._fix_factorials(expr)
        expr = self._fix_percentages(expr)
        expr = self._add_implicit_multiplication(expr)

        if not expr.strip():
            raise MathError("Empty expression")

        return expr

    def calculate(self, expression):
        try:
            clean_expr = self._preprocess_string(expression)
            tree = ast.parse(clean_expr, mode='eval').body
            result = self.safe_eval(tree)

            if isinstance(result, float):
                result = round(result, 14)
                if result % 1 == 0:
                    result = int(result)
            return self._check_size(result)
        except ZeroDivisionError:
            return "Error: Division by zero"
        except MathError as e:
            return f"Error: {str(e)}"
        except SyntaxError:
            return "Error: Syntax Error"
        except RecursionError:
            return "Error: Expression too complex"
        except Exception:
            return "Error: Unexpected Input"


# --- TERMINAL TESTING LOOP ---
if __name__ == "__main__":
    engine = MathEngine(is_degrees=True)

    print("--- Secure Math Engine Online ---")
    print("Type 'x' to stop.")

    while True:
        user_input = input("\nEnter equation:- ")

        if user_input.lower() == 'x':
            print("Shutting down engine...")
            break

        result = engine.calculate(user_input)
        print(f"Result: {result}")