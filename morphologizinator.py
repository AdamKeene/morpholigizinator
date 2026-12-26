import pgf
from chart import CategoryDB, cats, get_interchangeable_groups
from itertools import product

langs = {
    "es": "ParseSpa",
    "en": "ParseEng",
}

def _get_lang(pgf_file, lang_name):
    grammar = pgf.readPGF(pgf_file)
    return grammar.languages[lang_name]

def _parse_text(text, lang=None, pgf_file=None, lang_name=None):
    if lang is None:
        lang = _get_lang(pgf_file, lang_name)
    return get_tree_expr(text, lang)

def get_tree_expr(text, lang=None, pgf_file=None, lang_name=None):
    if lang is None:
        lang = _get_lang(pgf_file, lang_name)
    i = lang.parse(text)
    tree, expr = i.__next__()
    return tree, expr

def get_tree(text, lang=None, pgf_file=None, lang_name=None):
    tree, _ = _parse_text(text, lang, pgf_file, lang_name)
    return tree

def get_expr(text, lang=None, pgf_file=None, lang_name=None):
    _, expr = _parse_text(text, lang, pgf_file, lang_name)
    return expr

#retrieve word categories from chart.py
def get_category(fun, cats):
    for cat in cats:
        if fun in cat:
            return cat
    return None

# turn any accepted cats input into a list of lists of swappable functions
def _get_groups(cats, grammar=None):
    if isinstance(cats, CategoryDB):
        # the category db can't be looped over, so use its groups of swappable functions
        cats = get_interchangeable_groups()
    elif cats and isinstance(cats[0], str):
        cats = [cats]
    if grammar is None:
        return cats

    # drop functions the grammar doesn't have, and split up any with different types
    groups = []
    for cat in cats:
        by_type = {}
        for fun in cat:
            try:
                fun_type = str(grammar.functionType(fun))
            except KeyError:
                continue
            by_type.setdefault(fun_type, []).append(fun)
        groups.extend(by_type.values())
    return groups

def _contains(expr, cat):
    fun, args = expr.unpack()
    return fun in cat or any(_contains(arg, cat) for arg in args)

# substitutes one matching item at a time
# pass grammar to skip functions that it doesn't have
def substitute_one(expr, cats=cats, grammar=None):
    def replace(expr, cat):
        fun, args = expr.unpack()

        # make new tree
        if fun in cat:
            return [pgf.Expr(alt, args) for alt in cat if alt != fun]

        # else recurse into children
        results = []
        for i, arg in enumerate(args):
            for new_arg in replace(arg, cat):
                new_args = list(args)
                new_args[i] = new_arg
                results.append(pgf.Expr(fun, new_args))
        return results

    results = []
    for cat in _get_groups(cats, grammar):
        results.extend(replace(expr, cat))
    return results

# complete all valid substitutions for the whole text, one category at a time
def substitute_all(expr, cats=cats, grammar=None):
    def replace(expr, cat, target_fun):
        fun, args = expr.unpack()
        if fun in cat:
            fun = target_fun
        return pgf.Expr(fun, [replace(arg, cat, target_fun) for arg in args])

    root, _ = expr.unpack()
    results = []
    for cat in _get_groups(cats, grammar):
        # a category that isn't in the text would only give unchanged copies
        if _contains(expr, cat):
            results.extend([replace(expr, cat, alt) for alt in cat if alt != root])
    return results

# generate all possible combinations
def cartesian_substitution(expr, cats=cats, grammar=None):
    groups = _get_groups(cats, grammar)

    def combine(expr):
        fun, args = expr.unpack()
        # Recursively get all combinations for children, get cartesian product of children
        children_combinations = list(product(*[combine(arg) for arg in args]))
        # make substitutions
        return [pgf.Expr(alt, list(combo))
                for alt in get_category(fun, groups) or [fun]
                for combo in children_combinations]

    return combine(expr)

def separate_clause(expr, cats=cats):
    fun, args = expr.unpack()
    results = []
    if fun in cats['all_clauses']:
        results.append(expr)
    for arg in args:
        results.extend(separate_clause(arg))
    return results