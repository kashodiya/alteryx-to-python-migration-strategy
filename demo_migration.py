
#!/usr/bin/env python3
"""
Demonstration of the Alteryx Migration System

This script demonstrates how to use the migration system to convert
Alteryx workflows to Python code.
"""

import sys
import json
from pathlib import Path
from typing import List
from alteryx_migration_system import AlteryxMigrator
from migration_toolkit import BatchMigrator, MigrationValidator


def demo_single_workflow():
    """Demonstrate migrating a single workflow"""
    print("=" * 60)
    print("DEMO: Single Workflow Migration")
    print("=" * 60)
    
    migrator = AlteryxMigrator()
    workflow_file = "example_workflow.yxmd"
    
    if not Path(workflow_file).exists():
        print(f"Error: {workflow_file} not found!")
        return
    
    # Generate migration report
    print("\n1. Analyzing workflow...")
    report = migrator.generate_migration_report(workflow_file)
    print("Migration Report:")
    print(json.dumps(report, indent=2))
    
    # Convert workflow
    print("\n2. Converting workflow to Python...")
    python_code = migrator.convert_workflow(workflow_file, "converted_example.py")
    
    print("\n3. Generated Python Code:")
    print("-" * 40)
    print(python_code)
    print("-" * 40)
    
    # Validate the generated code
    print("\n4. Validating generated code...")
    validator = MigrationValidator()
    validation_result = validator.validate_syntax(python_code)
    
    if validation_result['valid']:
        print("✅ Generated code has valid Python syntax!")
    else:
        print(f"❌ Syntax error: {validation_result['error']}")
    
    print(f"\n5. Python code saved to: converted_example.py")


def demo_batch_migration():
    """Demonstrate batch migration of multiple workflows"""
    print("\n" + "=" * 60)
    print("DEMO: Batch Migration")
    print("=" * 60)
    
    # Create a sample directory with workflows
    workflows_dir = Path("sample_workflows")
    workflows_dir.mkdir(exist_ok=True)
    
    # Copy our example workflow to the sample directory
    import shutil
    if Path("example_workflow.yxmd").exists():
        shutil.copy("example_workflow.yxmd", workflows_dir / "customer_analysis.yxmd")
        print(f"Created sample workflow in {workflows_dir}")
    
    # Run batch migration
    batch_migrator = BatchMigrator("migrated_python_code")
    results = batch_migrator.migrate_directory(str(workflows_dir))
    
    print(f"\nBatch Migration Results:")
    print(f"✅ Successful: {len(results['successful'])}")
    print(f"❌ Failed: {len(results['failed'])}")
    
    # Show details of successful migrations
    for success in results['successful']:
        print(f"\n📁 {success['original']}")
        print(f"   → Python: {success['converted']}")
        print(f"   → Test: {success['test_script']}")
        print(f"   → Complexity: {success['report']['migration_complexity']}")
    
    # Generate migration guide
    guide = batch_migrator.generate_migration_guide(results)
    print(f"\n📖 Migration guide generated: migrated_python_code/MIGRATION_GUIDE.md")


def demo_custom_converter():
    """Demonstrate adding a custom converter"""
    print("\n" + "=" * 60)
    print("DEMO: Custom Converter")
    print("=" * 60)
    
    from alteryx_migration_system import ToolConverter, WorkflowNode
    
    class CustomReportConverter(ToolConverter):
        """Example custom converter for a hypothetical Report tool"""
        
        def convert(self, node: WorkflowNode) -> str:
            return f"""
# Custom Report Tool (Node {node.tool_id})
print("Generating report...")
print(f"Data shape: {{data_{node.connections[0] if node.connections else 'input'}.shape}}")
print(data_{node.connections[0] if node.connections else 'input'}.describe())
"""
        
        def get_imports(self) -> List[str]:
            return ['import pandas as pd']
    
    # Add custom converter to migrator
    migrator = AlteryxMigrator()
    migrator.add_custom_converter('CustomReportTool', CustomReportConverter())
    
    print("✅ Custom converter added for 'CustomReportTool'")
    print("This demonstrates how to extend the migration system for custom or unsupported tools.")


def show_migration_strategy():
    """Show the overall migration strategy and recommendations"""
    print("\n" + "=" * 60)
    print("ALTERYX TO PYTHON MIGRATION STRATEGY")
    print("=" * 60)
    
    strategy = """
🎯 MIGRATION APPROACH:

1. ASSESSMENT PHASE
   • Inventory all Alteryx workflows (.yxmd files)
   • Analyze tool usage and complexity
   • Identify custom tools and macros
   • Estimate migration effort

2. PREPARATION PHASE
   • Set up Python environment (pandas, numpy, etc.)
   • Create migration workspace
   • Backup original workflows
   • Plan testing strategy

3. MIGRATION PHASE
   • Use automated migration system for standard tools
   • Manual conversion for complex/custom tools
   • Create Python equivalents for macros
   • Implement error handling and logging

4. VALIDATION PHASE
   • Compare outputs between Alteryx and Python
   • Performance testing
   • User acceptance testing
   • Documentation updates

5. DEPLOYMENT PHASE
   • Schedule migration rollout
   • Train users on new Python workflows
   • Monitor and support transition
   • Decommission Alteryx workflows

📊 TOOL MAPPING:
   Alteryx Tool          → Python Equivalent
   ─────────────────────────────────────────
   Input                 → pd.read_csv/excel/sql
   Output                → df.to_csv/excel/sql
   Select                → df[columns] / df.rename()
   Filter                → df.query() / df[condition]
   Formula               → df['new_col'] = expression
   Join                  → pd.merge()
   Sort                  → df.sort_values()
   Summarize             → df.groupby().agg()
   Union                 → pd.concat()
   Sample                → df.sample()
   Unique                → df.drop_duplicates()
   Cross Tab             → pd.crosstab() / df.pivot_table()

🔧 RECOMMENDED PYTHON STACK:
   • pandas: Data manipulation and analysis
   • numpy: Numerical computing
   • sqlalchemy: Database connectivity
   • openpyxl/xlrd: Excel file handling
   • requests: HTTP requests (for Download tool)
   • matplotlib/seaborn: Data visualization
   • jupyter: Interactive development
   • pytest: Testing framework

💡 BEST PRACTICES:
   • Start with simple workflows first
   • Maintain data lineage documentation
   • Implement comprehensive testing
   • Use version control (Git)
   • Create reusable functions for common patterns
   • Add proper error handling and logging
   • Consider performance optimization for large datasets
"""
    
    print(strategy)


def main():
    """Main demonstration function"""
    print("🚀 ALTERYX TO PYTHON MIGRATION SYSTEM")
    print("=" * 60)
    print("This system helps you migrate from Alteryx to pure Python code")
    print("while leveraging your existing workflow investments.")
    
    try:
        # Run demonstrations
        demo_single_workflow()
        demo_batch_migration()
        demo_custom_converter()
        show_migration_strategy()
        
        print("\n" + "=" * 60)
        print("✅ DEMONSTRATION COMPLETE")
        print("=" * 60)
        print("\nNext Steps:")
        print("1. Place your .yxmd files in a directory")
        print("2. Run the batch migrator on your workflows")
        print("3. Review and test the generated Python code")
        print("4. Customize converters for any unsupported tools")
        print("5. Implement proper testing and validation")
        
        print(f"\nGenerated Files:")
        print(f"• converted_example.py - Single workflow conversion")
        print(f"• migrated_python_code/ - Batch migration results")
        print(f"• migrated_python_code/MIGRATION_GUIDE.md - Detailed guide")
        
    except Exception as e:
        print(f"❌ Error during demonstration: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

