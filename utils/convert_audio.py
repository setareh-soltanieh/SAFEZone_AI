#!/usr/bin/env python3
"""
Audio Converter Script
Converts .m4a files to .wav format using MoviePy
"""

import os
import glob
import argparse
from moviepy.audio.io.AudioFileClip import AudioFileClip


def convert_m4a_to_wav(m4a_path: str, wav_path: str) -> None:
    """
    Convert .m4a file to .wav format.
    
    Args:
        m4a_path (str): Path to the input .m4a file
        wav_path (str): Path to the output .wav file
    """
    try:
        audio = AudioFileClip(m4a_path)
        audio.write_audiofile(wav_path, logger=None)
        audio.close()
        print(f"✓ Converted {m4a_path} to {wav_path}")
        return True
    except Exception as e:
        print(f"✗ Error converting {m4a_path}: {str(e)}")
        return False


def convert_single_file(input_path: str, output_path: str = None) -> bool:
    """
    Convert a single .m4a file to .wav format.
    
    Args:
        input_path (str): Path to the input .m4a file
        output_path (str): Optional output path. If None, replaces .m4a with .wav
    
    Returns:
        bool: True if conversion successful, False otherwise
    """
    if not os.path.exists(input_path):
        print(f"✗ Input file not found: {input_path}")
        return False
    
    if not input_path.lower().endswith('.m4a'):
        print(f"✗ Input file must be .m4a format: {input_path}")
        return False
    
    if output_path is None:
        output_path = input_path.rsplit('.', 1)[0] + '.wav'
    
    return convert_m4a_to_wav(input_path, output_path)


def convert_directory(input_dir: str, output_dir: str = None, recursive: bool = False) -> dict:
    """
    Convert all .m4a files in a directory to .wav format.
    
    Args:
        input_dir (str): Directory containing .m4a files
        output_dir (str): Output directory. If None, saves in same directory as input
        recursive (bool): Whether to search subdirectories recursively
    
    Returns:
        dict: Results summary with success/failure counts
    """
    if not os.path.exists(input_dir):
        print(f"✗ Input directory not found: {input_dir}")
        return {"success": 0, "failed": 0, "errors": []}
    
    # Find all .m4a files
    pattern = "**/*.m4a" if recursive else "*.m4a"
    m4a_files = glob.glob(os.path.join(input_dir, pattern), recursive=recursive)
    
    if not m4a_files:
        print(f"No .m4a files found in {input_dir}")
        return {"success": 0, "failed": 0, "errors": []}
    
    print(f"Found {len(m4a_files)} .m4a files to convert:")
    for file in m4a_files:
        print(f"  - {file}")
    
    print("\n" + "="*60)
    print("CONVERTING AUDIO FILES")
    print("="*60)
    
    results = {"success": 0, "failed": 0, "errors": []}
    
    for m4a_file in m4a_files:
        filename = os.path.basename(m4a_file)
        
        # Determine output path
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
            wav_file = os.path.join(output_dir, filename.rsplit('.', 1)[0] + '.wav')
        else:
            wav_file = m4a_file.rsplit('.', 1)[0] + '.wav'
        
        print(f"\nProcessing: {filename}")
        
        if convert_m4a_to_wav(m4a_file, wav_file):
            results["success"] += 1
        else:
            results["failed"] += 1
            results["errors"].append(filename)
    
    # Print summary
    print("\n" + "="*60)
    print("CONVERSION SUMMARY")
    print("="*60)
    print(f"✓ Successfully converted: {results['success']} files")
    print(f"✗ Failed conversions: {results['failed']} files")
    
    if results["errors"]:
        print("\nFailed files:")
        for error_file in results["errors"]:
            print(f"  - {error_file}")
    
    return results


def main():
    """Main function with command line interface."""
    parser = argparse.ArgumentParser(
        description="Convert .m4a audio files to .wav format",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python convert_audio.py file.m4a                    # Convert single file
  python convert_audio.py file.m4a output.wav         # Convert with custom output name
  python convert_audio.py --dir ./audio               # Convert all .m4a files in directory
  python convert_audio.py --dir ./audio --output ./wav # Convert to specific output directory
  python convert_audio.py --dir ./audio --recursive   # Convert recursively in subdirectories
        """
    )
    
    parser.add_argument("input", nargs="?", help="Input .m4a file or directory")
    parser.add_argument("output", nargs="?", help="Output .wav file or directory")
    parser.add_argument("--dir", "-d", action="store_true", 
                       help="Process directory instead of single file")
    parser.add_argument("--recursive", "-r", action="store_true",
                       help="Search subdirectories recursively (only with --dir)")
    parser.add_argument("--output-dir", "-o", 
                       help="Output directory for batch conversion")
    
    args = parser.parse_args()
    
    if not args.input:
        parser.print_help()
        return
    
    if args.dir:
        # Directory conversion
        output_dir = args.output_dir or args.output
        convert_directory(args.input, output_dir, args.recursive)
    else:
        # Single file conversion
        convert_single_file(args.input, args.output)


if __name__ == "__main__":
    main()
