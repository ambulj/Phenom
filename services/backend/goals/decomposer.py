"""
Phenom Sub-Goal Decomposer
Decomposes complex multi-intent natural language goals into a directed acyclic graph (DAG)
of executable SubGoalPlan steps with explicit dependencies.
"""

import re
from typing import List, Dict, Any, Optional, Callable, Awaitable
from services.backend.schemas.goal_schemas import SubGoalPlan, GoalStatus


class SubGoalDecomposer:
    def __init__(self):
        pass

    def validate_and_sanitize_dag(self, sub_goals: List[SubGoalPlan]) -> List[SubGoalPlan]:
        """
        Validates the sub-goal dependency graph:
        1. Ensures all dependencies reference valid sub-goal names.
        2. Detects cycles using DFS. If a cycle is detected, removes the back-edge to preserve DAG property.
        """
        known_names = {sg.name for sg in sub_goals}

        # Clean invalid dependency names
        for sg in sub_goals:
            sg.depends_on = [dep for dep in sg.depends_on if dep in known_names and dep != sg.name]

        # Cycle detection and resolution
        adj: Dict[str, List[str]] = {sg.name: list(sg.depends_on) for sg in sub_goals}
        visited: Dict[str, int] = {}  # 0 = unvisited, 1 = visiting, 2 = visited

        def dfs(node: str, path: List[str]) -> bool:
            visited[node] = 1
            for neighbor in list(adj.get(node, [])):
                if visited.get(neighbor) == 1:
                    # Cycle detected: break edge (neighbor depends on node or vice versa)
                    adj[node].remove(neighbor)
                elif visited.get(neighbor) != 2:
                    dfs(neighbor, path + [neighbor])
            visited[node] = 2
            return False

        for sg in sub_goals:
            if visited.get(sg.name) != 2:
                dfs(sg.name, [sg.name])

        # Apply sanitized dependencies back to sub_goals
        for sg in sub_goals:
            sg.depends_on = adj[sg.name]

        return sub_goals

    async def decompose(
        self,
        goal_text: str,
        custom_planner: Optional[Callable[[str], Awaitable[List[Dict[str, Any]]]]] = None
    ) -> List[SubGoalPlan]:
        """
        Decomposes goal_text into a list of SubGoalPlan items.
        If custom_planner is provided, delegates to it and sanitizes the DAG.
        Otherwise, applies heuristic multi-intent parsing.
        """
        if custom_planner:
            raw_plans = await custom_planner(goal_text)
            plans = [SubGoalPlan(**p) if isinstance(p, dict) else p for p in raw_plans]
            return self.validate_and_sanitize_dag(plans)

        # Baseline heuristic decomposition
        text = goal_text.strip()

        # Check for numbered list: "1. Do X 2. Do Y"
        numbered_matches = re.findall(r"(?:^|\s)(\d+)\.\s*([^\d\n]+)", text)
        if len(numbered_matches) >= 2:
            sub_goals = []
            prev_name = None
            for idx, (num, content) in enumerate(numbered_matches):
                name = f"step_{idx + 1}"
                deps = [prev_name] if prev_name else []
                sub_goals.append(SubGoalPlan(
                    name=name,
                    description=content.strip(),
                    depends_on=deps
                ))
                prev_name = name
            return self.validate_and_sanitize_dag(sub_goals)

        # Check for sequential keywords: "then", "after that", "followed by"
        seq_parts = re.split(r"\b(?:then|after that|followed by)\b", text, flags=re.IGNORECASE)
        if len(seq_parts) >= 2:
            sub_goals = []
            prev_name = None
            for idx, part in enumerate(seq_parts):
                part_clean = part.strip()
                if part_clean:
                    name = f"phase_{idx + 1}"
                    deps = [prev_name] if prev_name else []
                    sub_goals.append(SubGoalPlan(
                        name=name,
                        description=part_clean,
                        depends_on=deps
                    ))
                    prev_name = name
            if len(sub_goals) >= 2:
                return self.validate_and_sanitize_dag(sub_goals)

        # Check for parallel conjunctions: "and also", "while also", ";"
        par_parts = re.split(r"(?:;|\band also\b|\bwhile also\b)", text, flags=re.IGNORECASE)
        if len(par_parts) >= 2:
            sub_goals = []
            for idx, part in enumerate(par_parts):
                part_clean = part.strip()
                if part_clean:
                    sub_goals.append(SubGoalPlan(
                        name=f"task_{idx + 1}",
                        description=part_clean,
                        depends_on=[]  # Independent / parallel
                    ))
            if len(sub_goals) >= 2:
                return self.validate_and_sanitize_dag(sub_goals)

        # Single goal fallback
        return [
            SubGoalPlan(
                name="main_task",
                description=goal_text,
                depends_on=[]
            )
        ]


sub_goal_decomposer = SubGoalDecomposer()
