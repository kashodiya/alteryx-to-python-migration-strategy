
#!/usr/bin/env python3
"""
Alteryx Migration Toolkit - Extended Utilities

This module provides additional utilities for the Alteryx to Python migration process,
including batch processing, validation, and advanced tool converters.
"""

import os
import json
import pandas as pd
from pathlib import Path
from typing import Dict, List, Any, Optional
from alteryx_migration_system import AlteryxMigrator, ToolConverter, WorkflowNode
import logging


class FormulaConverter(ToolConverter):
    """Converts Alteryx Formula tool to Python"""
    
    def convert(self, node: WorkflowNode) -> str:
        config = node.properties.get('Configuration', {})
        formulas = config.get('FormulaFields', {}).get('FormulaField', [])
        
        if isinstance(formulas, dict):
            formulas = [formulas]
        
        code_lines = [f"# Formula Tool (Node {node.tool_id})"]
        code_lines.append(f"data_{node.tool_id} = data_{node.connections[0] if node.connections else 'input'}.copy()")
        
        for formula in formulas:
            field_name = formula.get('@field', 'NewField')
            expression = formula.get('@expression', '')
            field_type = formula.get('@type', 'String')
            
            # Convert Alteryx expression to pandas - simplified conversion
            pandas_expr = self._convert_alteryx_expression(expression)
            
            code_lines.append(f"data_{node.tool_id}['{field_name}'] = {pandas_expr}")
        
        return '\n'.join(code_lines)
    
    def _convert_alteryx_expression(self, expression: str) -> str:
        """Convert Alteryx formula expression to pandas expression"""
        # Basic conversions - this would need to be much more comprehensive
        conversions = {
            '[': 'data_' + (self.current_node_id if hasattr(self, 'current_node_id') else 'input') + "['",
            ']': "']",
            'TONUMBER(': 'pd.to_numeric(',
            'TOSTRING(': 'str(',
            'DATETIME(': 'pd.to_datetime(',
            'LENGTH(': 'len(',
            'UPPER(': 'str.upper(',
            'LOWER(': 'str.lower(',
            'TRIM(': 'str.strip(',
        }
        
        result = expression
        for alteryx_func, pandas_func in conversions.items():
            result = result.replace(alteryx_func, pandas_func)
        
        return result
    
    def get_imports(self) -> List[str]:
        return ['import pandas as pd']


class JoinConverter(ToolConverter):
    """Converts Alteryx Join tool to Python"""
    
    def convert(self, node: WorkflowNode) -> str:
        config = node.properties.get('Configuration', {})
        join_info = config.get('JoinInfo', {})
        
        left_input = node.connections[0] if len(node.connections) > 0 else 'left_input'
        right_input = node.connections[1] if len(node.connections) > 1 else 'right_input'
        
        # Extract join keys
        left_keys = []
        right_keys = []
        
        if 'Left' in join_info:
            left_keys = [join_info['Left']]
        if 'Right' in join_info:
            right_keys = [join_info['Right']]
        
        code = f"""
# Join Tool (Node {node.tool_id})
# Inner join result
data_{node.tool_id}_inner = pd.merge(
    data_{left_input}, 
    data_{right_input}, 
    left_on={left_keys}, 
    right_on={right_keys}, 
    how='inner'
)

# Left join result (records only in left)
data_{node.tool_id}_left = pd.merge(
    data_{left_input}, 
    data_{right_input}, 
    left_on={left_keys}, 
    right_on={right_keys}, 
    how='left',
    indicator=True
).query('_merge == "left_only"').drop('_merge', axis=1)

# Right join result (records only in right)
data_{node.tool_id}_right = pd.merge(
    data_{left_input}, 
    data_{right_input}, 
    left_on={left_keys}, 
    right_on={right_keys}, 
    how='right',
    indicator=True
).query('_merge == "right_only"').drop('_merge', axis=1)
"""
        return code.strip()
    
    def get_imports(self) -> List[str]:
        return ['import pandas as pd']


class SortConverter(ToolConverter):
    """Converts Alteryx Sort tool to Python"""
    
    def convert(self, node: WorkflowNode) -> str:
        config = node.properties.get('Configuration', {})
        sort_info = config.get('SortInfo', {})
        
        sort_fields = []
        ascending = []
        
        if 'Field' in sort_info:
            fields = sort_info['Field']
            if isinstance(fields, dict):
                fields = [fields]
            
            for field in fields:
                field_name = field.get('@field', '')
                order = field.get('@order', 'Asc')
                sort_fields.append(field_name)
                ascending.append(order == 'Asc')
        
        code = f"""
# Sort Tool (Node {node.tool_id})
data_{node.tool_id} = data_{node.connections[0] if node.connections else 'input'}.sort_values(
    by={sort_fields},
    ascending={ascending}
).reset_index(drop=True)
"""
        return code.strip()
    
    def get_imports(self) -> List[str]:
        return ['import pandas as pd']


class SummarizeConverter(ToolConverter):
    """Converts Alteryx Summarize tool to Python"""
    
    def convert(self, node: WorkflowNode) -> str:
        config = node.properties.get('Configuration', {})
        group_fields = []
        agg_fields = {}
        
        # Parse GroupByFields
        if 'GroupByFields' in config:
            group_by = config['GroupByFields'].get('Field', [])
            if isinstance(group_by, dict):
                group_by = [group_by]
            group_fields = [f.get('@field', '') for f in group_by]
        
        # Parse SummarizeFields
        if 'SummarizeFields' in config:
            summarize = config['SummarizeFields'].get('Field', [])
            if isinstance(summarize, dict):
                summarize = [summarize]
            
            for field in summarize:
                field_name = field.get('@field', '')
                action = field.get('@action', 'Sum')
                
                # Map Alteryx actions to pandas aggregation functions
                action_map = {
                    'Sum': 'sum',
                    'Count': 'count',
                    'CountDistinct': 'nunique',
                    'Avg': 'mean',
                    'Min': 'min',
                    'Max': 'max',
                    'StdDev': 'std',
                    'Var': 'var'
                }
                
                pandas_action = action_map.get(action, 'sum')
                agg_fields[field_name] = pandas_action
        
        if group_fields:
            code = f"""
# Summarize Tool (Node {node.tool_id})
data_{node.tool_id} = data_{node.connections[0] if node.connections else 'input'}.groupby({group_fields}).agg({agg_fields}).reset_index()
"""
        else:
            code = f"""
# Summarize Tool (Node {node.tool_id})
data_{node.tool_id} = data_{node.connections[0] if node.connections else 'input'}.agg({agg_fields}).to_frame().T
"""
        
        return code.strip()
    
    def get_imports(self) -> List[str]:
        return ['import pandas as pd']


class MigrationValidator:
    """Validates migrated Python code and provides testing utilities"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def validate_syntax(self, python_code: str) -> Dict[str, Any]:
        """Check if generated Python code has valid syntax"""
        try:
            compile(python_code, '<string>', 'exec')
            return {'valid': True, 'error': None}
        except SyntaxError as e:
            return {'valid': False, 'error': str(e), 'line': e.lineno}
    
    def generate_test_data(self, workflow_nodes: List[WorkflowNode]) -> Dict[str, pd.DataFrame]:
        """Generate sample test data for workflow validation"""
        test_data = {}
        
        # Find input nodes (TextInput, Input tools)
        for node in workflow_nodes:
            if 'TextInput' in node.tool_type or 'Input' in node.tool_type:
                # Generate sample data based on node configuration
                config = node.properties.get('Configuration', {})
                fields = config.get('Fields', {}).get('Field', [])
                
                if isinstance(fields, dict):
                    fields = [fields]
                
                sample_data = {}
                for field in fields:
                    field_name = field.get('@name', f'Field_{len(sample_data)}')
                    field_type = field.get('@type', 'String')
                    
                    # Generate sample data based on type
                    if field_type in ['Int16', 'Int32', 'Int64']:
                        sample_data[field_name] = [1, 2, 3, 4, 5]
                    elif field_type in ['Float', 'Double']:
                        sample_data[field_name] = [1.1, 2.2, 3.3, 4.4, 5.5]
                    elif field_type == 'Bool':
                        sample_data[field_name] = [True, False, True, False, True]
                    else:  # String or other
                        sample_data[field_name] = ['A', 'B', 'C', 'D', 'E']
                
                test_data[f'data_{node.tool_id}'] = pd.DataFrame(sample_data)
        
        return test_data
    
    def create_test_script(self, python_code: str, test_data: Dict[str, pd.DataFrame]) -> str:
        """Create a test script that can be run to validate the migration"""
        test_script = f'''
"""
Test script for migrated Alteryx workflow
"""
import pandas as pd
import numpy as np

# Test data setup
{chr(10).join([f"{name} = {df.to_dict('list')}" for name, df in test_data.items()])}
{chr(10).join([f"{name} = pd.DataFrame({name})" for name in test_data.keys()])}

# Original migrated code
{python_code}

# Validation
print("Migration test completed successfully!")
print("Data shapes:")
for var_name in dir():
    if var_name.startswith('data_') and isinstance(eval(var_name), pd.DataFrame):
        print(f"{var_name}: {eval(var_name).shape}")
'''
        return test_script


class BatchMigrator:
    """Handles batch migration of multiple Alteryx workflows"""
    
    def __init__(self, output_dir: str = "migrated_workflows"):
        self.migrator = AlteryxMigrator()
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Add extended converters
        self.migrator.add_custom_converter('AlteryxBasePluginsGui.Formula.Formula', FormulaConverter())
        self.migrator.add_custom_converter('AlteryxBasePluginsGui.Join.Join', JoinConverter())
        self.migrator.add_custom_converter('AlteryxBasePluginsGui.Sort.Sort', SortConverter())
        self.migrator.add_custom_converter('AlteryxBasePluginsGui.Summarize.Summarize', SummarizeConverter())
    
    def migrate_directory(self, input_dir: str) -> Dict[str, Any]:
        """Migrate all .yxmd files in a directory"""
        input_path = Path(input_dir)
        results = {
            'successful': [],
            'failed': [],
            'reports': {}
        }
        
        for yxmd_file in input_path.glob("*.yxmd"):
            try:
                # Generate migration report
                report = self.migrator.generate_migration_report(str(yxmd_file))
                results['reports'][yxmd_file.name] = report
                
                # Convert workflow
                output_file = self.output_dir / f"{yxmd_file.stem}.py"
                python_code = self.migrator.convert_workflow(str(yxmd_file), str(output_file))
                
                # Create test script
                validator = MigrationValidator()
                nodes = self.migrator.parse_workflow(str(yxmd_file))
                test_data = validator.generate_test_data(nodes)
                test_script = validator.create_test_script(python_code, test_data)
                
                test_file = self.output_dir / f"test_{yxmd_file.stem}.py"
                with open(test_file, 'w') as f:
                    f.write(test_script)
                
                results['successful'].append({
                    'original': str(yxmd_file),
                    'converted': str(output_file),
                    'test_script': str(test_file),
                    'report': report
                })
                
            except Exception as e:
                results['failed'].append({
                    'file': str(yxmd_file),
                    'error': str(e)
                })
        
        # Generate summary report
        summary_file = self.output_dir / "migration_summary.json"
        with open(summary_file, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        
        return results
    
    def generate_migration_guide(self, results: Dict[str, Any]) -> str:
        """Generate a comprehensive migration guide"""
        guide = f"""
# Alteryx to Python Migration Guide

## Migration Summary
- **Successful migrations**: {len(results['successful'])}
- **Failed migrations**: {len(results['failed'])}

## Next Steps

### 1. Review Generated Code
Each migrated workflow has been converted to Python code using pandas and other libraries.
Review the generated `.py` files in the `{self.output_dir}` directory.

### 2. Run Test Scripts
Test scripts have been generated for each workflow:
```bash
"""
        
        for success in results['successful']:
            guide += f"python {success['test_script']}\n"
        
        guide += """```

### 3. Manual Review Required
The following tool types may require manual review and adjustment:

"""
        
        # Collect unsupported tools
        unsupported_tools = set()
        for report in results['reports'].values():
            for tool_type, count in report['tool_breakdown'].items():
                if 'Unknown' in tool_type or tool_type not in self.migrator.converters:
                    unsupported_tools.add(tool_type)
        
        for tool in unsupported_tools:
            guide += f"- {tool}\n"
        
        guide += """
### 4. Dependencies
Make sure you have the following Python packages installed:
```bash
pip install pandas numpy requests openpyxl xlrd
```

### 5. Common Migration Patterns

#### Data Input/Output
- Alteryx Input tools → `pd.read_csv()`, `pd.read_excel()`, etc.
- Alteryx Output tools → `df.to_csv()`, `df.to_excel()`, etc.

#### Data Transformation
- Alteryx Select tool → DataFrame column selection and renaming
- Alteryx Filter tool → DataFrame `.query()` method
- Alteryx Formula tool → DataFrame column assignment with expressions
- Alteryx Join tool → `pd.merge()` function
- Alteryx Sort tool → DataFrame `.sort_values()` method
- Alteryx Summarize tool → DataFrame `.groupby()` and `.agg()` methods

### 6. Performance Considerations
- Use `.copy()` when creating new DataFrames to avoid SettingWithCopyWarning
- Consider using `.query()` for complex filtering operations
- Use vectorized operations instead of loops when possible
- For large datasets, consider using Dask for parallel processing

### 7. Error Handling
Add proper error handling to your migrated code:
```python
try:
    # Your data processing code
    result = process_data(df)
except Exception as e:
    print(f"Error processing data: {e}")
    # Handle error appropriately
```
"""
        
        guide_file = self.output_dir / "MIGRATION_GUIDE.md"
        with open(guide_file, 'w') as f:
            f.write(guide)
        
        return guide


def main():
    """Example usage of the migration toolkit"""
    print("Alteryx Migration Toolkit")
    print("=" * 50)
    
    # Example: Batch migrate all workflows in a directory
    batch_migrator = BatchMigrator()
    
    # You would replace this with your actual Alteryx workflows directory
    input_directory = "alteryx_workflows"
    
    if Path(input_directory).exists():
        print(f"Migrating workflows from {input_directory}...")
        results = batch_migrator.migrate_directory(input_directory)
        
        print(f"\nMigration completed!")
        print(f"Successful: {len(results['successful'])}")
        print(f"Failed: {len(results['failed'])}")
        
        # Generate migration guide
        guide = batch_migrator.generate_migration_guide(results)
        print(f"\nMigration guide generated: {batch_migrator.output_dir}/MIGRATION_GUIDE.md")
        
    else:
        print(f"Directory {input_directory} not found.")
        print("Please create the directory and place your .yxmd files there.")
        
        # Create example directory structure
        Path(input_directory).mkdir(exist_ok=True)
        print(f"Created {input_directory} directory for you.")


if __name__ == "__main__":
    main()

