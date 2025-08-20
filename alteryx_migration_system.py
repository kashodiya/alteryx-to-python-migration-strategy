#!/usr/bin/env python3
"""
Alteryx to Python Migration System

This system parses Alteryx workflow XML files (.yxmd) and generates equivalent Python code
using pandas, numpy, and other common data science libraries.
"""

import xml.etree.ElementTree as ET
import json
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
import re
from dataclasses import dataclass, field
from abc import ABC, abstractmethod


@dataclass
class WorkflowNode:
    """Represents a single node in an Alteryx workflow"""
    tool_id: str
    tool_type: str
    position: Tuple[int, int]
    properties: Dict[str, Any]
    connections: List[str] = field(default_factory=list)
    python_code: str = ""
    imports: List[str] = field(default_factory=list)


class ToolConverter(ABC):
    """Abstract base class for tool converters"""
    
    @abstractmethod
    def convert(self, node: WorkflowNode) -> str:
        """Convert an Alteryx tool to Python code"""
        pass
    
    @abstractmethod
    def get_imports(self) -> List[str]:
        """Return required imports for this tool"""
        pass


class TextInputConverter(ToolConverter):
    """Converts Alteryx Text Input tool to Python"""
    
    def convert(self, node: WorkflowNode) -> str:
        config = node.properties.get('Configuration', {})
        fields = config.get('Fields', {}).get('Field', [])
        data_rows = config.get('Data', {}).get('r', [])
        
        # Extract field names
        if isinstance(fields, dict):
            fields = [fields]
        field_names = [f.get('@name', f'Field{i+1}') for i, f in enumerate(fields)]
        
        # Extract data
        rows = []
        if isinstance(data_rows, dict):
            data_rows = [data_rows]
        
        for row in data_rows:
            cells = row.get('c', [])
            if isinstance(cells, str):
                cells = [cells]
            elif isinstance(cells, dict):
                cells = [cells.get('#text', cells)]
            elif isinstance(cells, list):
                # Handle list of cells, extract text content
                processed_cells = []
                for cell in cells:
                    if isinstance(cell, dict):
                        processed_cells.append(cell.get('#text', str(cell)))
                    else:
                        processed_cells.append(str(cell))
                cells = processed_cells
            rows.append(cells)
        
        # Generate Python code
        code = f"""
# Text Input Tool (Node {node.tool_id})
data_{node.tool_id} = pd.DataFrame({rows}, columns={field_names})
"""
        return code.strip()
    
    def get_imports(self) -> List[str]:
        return ['import pandas as pd']


class DownloadConverter(ToolConverter):
    """Converts Alteryx Download tool to Python"""
    
    def convert(self, node: WorkflowNode) -> str:
        config = node.properties.get('Configuration', {})
        url_field = config.get('URLField', 'URL')
        
        code = f"""
# Download Tool (Node {node.tool_id})
def download_urls(df, url_column='{url_field}'):
    import requests
    results = []
    for idx, row in df.iterrows():
        try:
            response = requests.get(row[url_column])
            results.append({{
                'URL': row[url_column],
                'Status': response.status_code,
                'Content': response.text if response.status_code == 200 else '',
                'Headers': str(dict(response.headers))
            }})
        except Exception as e:
            results.append({{
                'URL': row[url_column],
                'Status': -1,
                'Content': '',
                'Headers': '',
                'Error': str(e)
            }})
    return pd.DataFrame(results)

data_{node.tool_id} = download_urls(data_{node.connections[0] if node.connections else 'input'})
"""
        return code.strip()
    
    def get_imports(self) -> List[str]:
        return ['import pandas as pd', 'import requests']


class SelectConverter(ToolConverter):
    """Converts Alteryx Select tool to Python"""
    
    def convert(self, node: WorkflowNode) -> str:
        config = node.properties.get('Configuration', {})
        
        # Try different possible field locations in the XML structure
        fields = []
        if 'OrderChanged' in config and 'Field' in config['OrderChanged']:
            fields = config['OrderChanged']['Field']
        elif 'SelectFields' in config and 'SelectField' in config['SelectFields']:
            fields = config['SelectFields']['SelectField']
        elif 'Field' in config:
            fields = config['Field']
        
        if isinstance(fields, dict):
            fields = [fields]
        
        selected_fields = []
        renames = {}
        
        for field in fields:
            # Handle different attribute names
            selected = field.get('@selected', field.get('selected', 'True'))
            if selected == 'True' or selected is True:
                original_name = field.get('@field', field.get('@name', field.get('field', '')))
                new_name = field.get('@rename', field.get('rename', original_name))
                
                if original_name:
                    selected_fields.append(original_name)
                    if new_name != original_name and new_name:
                        renames[original_name] = new_name
        
        input_data = f"data_{node.connections[0]}" if node.connections else "input_data"
        
        # If no fields found, select all columns
        if not selected_fields:
            code = f"""
# Select Tool (Node {node.tool_id}) - No specific fields selected, keeping all
data_{node.tool_id} = {input_data}.copy()
"""
        else:
            code = f"""
# Select Tool (Node {node.tool_id})
data_{node.tool_id} = {input_data}[{selected_fields}].copy()
"""
        
        if renames:
            code += f"data_{node.tool_id} = data_{node.tool_id}.rename(columns={renames})\n"
        
        return code.strip()
    
    def get_imports(self) -> List[str]:
        return ['import pandas as pd']


class FilterConverter(ToolConverter):
    """Converts Alteryx Filter tool to Python"""
    
    def convert(self, node: WorkflowNode) -> str:
        config = node.properties.get('Configuration', {})
        expression = config.get('Expression', '')
        
        # Handle case where expression might be a dict or other type
        if isinstance(expression, dict):
            expression = expression.get('#text', str(expression))
        elif not isinstance(expression, str):
            expression = str(expression)
        
        # Convert Alteryx expression to pandas query
        # This is a simplified conversion - would need more sophisticated parsing
        pandas_expression = expression.replace('[', '').replace(']', '')
        
        input_data = f"data_{node.connections[0]}" if node.connections else "input_data"
        
        code = f"""
# Filter Tool (Node {node.tool_id})
# Original expression: {expression}
data_{node.tool_id}_true = {input_data}.query('{pandas_expression}').copy()
data_{node.tool_id}_false = {input_data}.query('not ({pandas_expression})').copy()
"""
        return code.strip()
    
    def get_imports(self) -> List[str]:
        return ['import pandas as pd']


class OutputConverter(ToolConverter):
    """Converts Alteryx Output tool to Python"""
    
    def convert(self, node: WorkflowNode) -> str:
        config = node.properties.get('Configuration', {})
        file_path = config.get('File', f'output_{node.tool_id}.csv')
        
        # Handle case where file_path might be a dict
        if isinstance(file_path, dict):
            file_path = file_path.get('#text', f'output_{node.tool_id}.csv')
        
        input_data = f"data_{node.connections[0]}" if node.connections else "input_data"
        
        code = f"""
# Output Tool (Node {node.tool_id})
{input_data}.to_csv('{file_path}', index=False)
print(f"Data saved to {file_path}")
"""
        return code.strip()
    
    def get_imports(self) -> List[str]:
        return ['import pandas as pd']


class AlteryxMigrator:
    """Main class for migrating Alteryx workflows to Python"""
    
    def __init__(self):
        self.converters = {
            'AlteryxBasePluginsGui.TextInput.TextInput': TextInputConverter(),
            'AlteryxConnectorGui.Download.Download': DownloadConverter(),
            'AlteryxBasePluginsGui.AlteryxSelect.AlteryxSelect': SelectConverter(),
            'AlteryxBasePluginsGui.Filter.Filter': FilterConverter(),
            'AlteryxBasePluginsGui.DbFileOutput.DbFileOutput': OutputConverter(),
        }
        
    def parse_workflow(self, xml_file_path: str) -> List[WorkflowNode]:
        """Parse Alteryx workflow XML and extract nodes"""
        tree = ET.parse(xml_file_path)
        root = tree.getroot()
        
        nodes = []
        connections = {}
        
        # Parse nodes
        for node_elem in root.findall('.//Node'):
            tool_id = node_elem.get('ToolID')
            
            # Get GUI settings for position
            gui_settings = node_elem.find('GuiSettings')
            plugin = gui_settings.get('Plugin') if gui_settings is not None else 'Unknown'
            position_elem = gui_settings.find('Position') if gui_settings is not None else None
            position = (
                int(position_elem.get('x', 0)),
                int(position_elem.get('y', 0))
            ) if position_elem is not None else (0, 0)
            
            # Get properties
            properties_elem = node_elem.find('Properties')
            properties = self._xml_to_dict(properties_elem) if properties_elem is not None else {}
            
            node = WorkflowNode(
                tool_id=tool_id,
                tool_type=plugin,
                position=position,
                properties=properties
            )
            nodes.append(node)
        
        # Parse connections
        for connection_elem in root.findall('.//Connection'):
            origin = connection_elem.get('Origin')
            destination = connection_elem.get('Destination')
            
            if destination not in connections:
                connections[destination] = []
            connections[destination].append(origin)
        
        # Add connections to nodes
        for node in nodes:
            if node.tool_id in connections:
                node.connections = connections[node.tool_id]
        
        return nodes
    
    def _xml_to_dict(self, element) -> Dict[str, Any]:
        """Convert XML element to dictionary"""
        result = {}
        
        # Add attributes
        if element.attrib:
            for key, value in element.attrib.items():
                result[f'@{key}'] = value
        
        # Add text content
        if element.text and element.text.strip():
            result['#text'] = element.text.strip()
        
        # Add child elements
        for child in element:
            child_dict = self._xml_to_dict(child)
            
            if child.tag in result:
                # Convert to list if multiple elements with same tag
                if not isinstance(result[child.tag], list):
                    result[child.tag] = [result[child.tag]]
                result[child.tag].append(child_dict)
            else:
                result[child.tag] = child_dict
        
        return result
    
    def convert_workflow(self, xml_file_path: str, output_file_path: str = None) -> str:
        """Convert Alteryx workflow to Python code"""
        nodes = self.parse_workflow(xml_file_path)
        
        # Sort nodes by position (top to bottom, left to right)
        nodes.sort(key=lambda n: (n.position[1], n.position[0]))
        
        all_imports = set()
        python_code_blocks = []
        
        # Add header
        python_code_blocks.append(f'''"""
Generated Python code from Alteryx workflow: {Path(xml_file_path).name}
Generated by Alteryx Migration System
"""
''')
        
        # Convert each node
        for node in nodes:
            if node.tool_type in self.converters:
                converter = self.converters[node.tool_type]
                code = converter.convert(node)
                imports = converter.get_imports()
                
                all_imports.update(imports)
                python_code_blocks.append(code)
            else:
                # Unknown tool type
                python_code_blocks.append(f'''
# Unknown Tool Type: {node.tool_type} (Node {node.tool_id})
# Manual conversion required
# Properties: {node.properties}
print("Warning: Unknown tool type {node.tool_type} requires manual conversion")
''')
        
        # Combine imports and code
        imports_code = '\n'.join(sorted(all_imports))
        workflow_code = '\n\n'.join(python_code_blocks)
        
        final_code = f"{imports_code}\n\n{workflow_code}"
        
        # Save to file if specified
        if output_file_path:
            with open(output_file_path, 'w') as f:
                f.write(final_code)
            print(f"Python code saved to {output_file_path}")
        
        return final_code
    
    def add_custom_converter(self, tool_type: str, converter: ToolConverter):
        """Add a custom converter for a specific tool type"""
        self.converters[tool_type] = converter
    
    def generate_migration_report(self, xml_file_path: str) -> Dict[str, Any]:
        """Generate a report about the migration complexity and requirements"""
        nodes = self.parse_workflow(xml_file_path)
        
        tool_counts = {}
        supported_tools = 0
        unsupported_tools = 0
        
        for node in nodes:
            tool_type = node.tool_type
            tool_counts[tool_type] = tool_counts.get(tool_type, 0) + 1
            
            if tool_type in self.converters:
                supported_tools += 1
            else:
                unsupported_tools += 1
        
        return {
            'total_nodes': len(nodes),
            'supported_nodes': supported_tools,
            'unsupported_nodes': unsupported_tools,
            'tool_breakdown': tool_counts,
            'migration_complexity': 'Low' if unsupported_tools == 0 else 'Medium' if unsupported_tools < len(nodes) * 0.3 else 'High'
        }


def main():
    """Example usage of the migration system"""
    migrator = AlteryxMigrator()
    
    # Example workflow file (you would use your actual .yxmd files)
    workflow_file = "example_workflow.yxmd"
    
    if Path(workflow_file).exists():
        # Generate migration report
        report = migrator.generate_migration_report(workflow_file)
        print("Migration Report:")
        print(json.dumps(report, indent=2))
        
        # Convert workflow
        python_code = migrator.convert_workflow(workflow_file, "converted_workflow.py")
        print("\nGenerated Python Code:")
        print(python_code)
    else:
        print(f"Workflow file {workflow_file} not found.")
        print("Place your .yxmd files in the same directory and update the file path.")


if __name__ == "__main__":
    main()
