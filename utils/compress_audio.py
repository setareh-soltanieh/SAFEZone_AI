#!/usr/bin/env python3
"""
Audio Compression Script
Reduces the size of audio files by adjusting sample rate, bit depth, and channels
"""

import os
import argparse
import glob
from moviepy.audio.io.AudioFileClip import AudioFileClip
import numpy as np


def get_audio_info(file_path: str) -> dict:
    """
    Get audio file information including size, duration, sample rate, etc.
    
    Args:
        file_path (str): Path to the audio file
    
    Returns:
        dict: Audio file information
    """
    try:
        audio = AudioFileClip(file_path)
        
        # Get file size
        file_size = os.path.getsize(file_path)
        file_size_mb = file_size / (1024 * 1024)
        
        # Get audio properties
        duration = audio.duration
        fps = audio.fps
        n_channels = audio.nchannels
        
        # Calculate bit rate (approximate)
        bit_rate = (file_size * 8) / duration if duration > 0 else 0
        
        audio.close()
        
        return {
            "file_size_bytes": file_size,
            "file_size_mb": file_size_mb,
            "duration_seconds": duration,
            "sample_rate": fps,
            "channels": n_channels,
            "bit_rate": bit_rate
        }
    except Exception as e:
        print(f"Error reading audio info: {str(e)}")
        return None


def compress_audio(input_path: str, output_path: str = None, 
                  target_size_mb: float = None, 
                  sample_rate: int = None, 
                  channels: int = None,
                  quality: str = "medium") -> bool:
    """
    Compress audio file by reducing sample rate, channels, and bit depth.
    
    Args:
        input_path (str): Path to input audio file
        output_path (str): Path to output file (if None, adds '_compressed' suffix)
        target_size_mb (float): Target file size in MB (approximate)
        sample_rate (int): Target sample rate (Hz)
        channels (int): Number of channels (1=mono, 2=stereo)
        quality (str): Quality preset ('low', 'medium', 'high')
    
    Returns:
        bool: True if compression successful, False otherwise
    """
    try:
        # Load audio file
        audio = AudioFileClip(input_path)
        
        # Get original info
        original_info = get_audio_info(input_path)
        if not original_info:
            return False
        
        print(f"Original file info:")
        print(f"  Size: {original_info['file_size_mb']:.2f} MB")
        print(f"  Duration: {original_info['duration_seconds']:.2f} seconds")
        print(f"  Sample rate: {original_info['sample_rate']} Hz")
        print(f"  Channels: {original_info['channels']}")
        
        # Set default output path
        if output_path is None:
            name, ext = os.path.splitext(input_path)
            output_path = f"{name}_compressed{ext}"
        
        # Apply quality presets if not specified
        if quality == "low":
            if sample_rate is None:
                sample_rate = 16000  # 16 kHz
            if channels is None:
                channels = 1  # Mono
        elif quality == "medium":
            if sample_rate is None:
                sample_rate = 22050  # 22.05 kHz
            if channels is None:
                channels = 1  # Mono
        elif quality == "high":
            if sample_rate is None:
                sample_rate = 44100  # 44.1 kHz
            if channels is None:
                channels = 2  # Stereo
        
        # Apply compression settings
        compressed_audio = audio
        
        # Convert channels if needed
        if channels and channels != original_info['channels']:
            if channels == 1 and original_info['channels'] == 2:
                print("Converting stereo to mono")
                # Convert stereo to mono by averaging left and right channels
                compressed_audio = compressed_audio.audio.to_mono()
            elif channels == 2 and original_info['channels'] == 1:
                print("Converting mono to stereo")
                # Convert mono to stereo by duplicating the channel
                compressed_audio = compressed_audio.audio.to_stereo()
        
        # Write compressed file
        print(f"Writing compressed file to: {output_path}")
        
        # Prepare write parameters
        write_params = {
            'logger': None,
            'verbose': False,
            'codec': 'pcm_s16le'  # 16-bit PCM for better compression
        }
        
        # Add fps parameter for resampling
        if sample_rate and sample_rate != original_info['sample_rate']:
            print(f"Resampling from {original_info['sample_rate']} Hz to {sample_rate} Hz")
            write_params['fps'] = sample_rate
        
        compressed_audio.write_audiofile(output_path, **write_params)
        
        # Clean up
        compressed_audio.close()
        audio.close()
        
        # Get compressed file info
        compressed_info = get_audio_info(output_path)
        if compressed_info:
            compression_ratio = (1 - compressed_info['file_size_mb'] / original_info['file_size_mb']) * 100
            
            print(f"\nCompression results:")
            print(f"  Original size: {original_info['file_size_mb']:.2f} MB")
            print(f"  Compressed size: {compressed_info['file_size_mb']:.2f} MB")
            print(f"  Size reduction: {compression_ratio:.1f}%")
            print(f"  New sample rate: {compressed_info['sample_rate']} Hz")
            print(f"  New channels: {compressed_info['channels']}")
        
        return True
        
    except Exception as e:
        print(f"Error compressing audio: {str(e)}")
        return False


def compress_directory(input_dir: str, output_dir: str = None, 
                      quality: str = "medium", recursive: bool = False) -> dict:
    """
    Compress all audio files in a directory.
    
    Args:
        input_dir (str): Directory containing audio files
        output_dir (str): Output directory (if None, saves in same directory)
        quality (str): Quality preset
        recursive (bool): Search subdirectories
    
    Returns:
        dict: Compression results summary
    """
    if not os.path.exists(input_dir):
        print(f"Input directory not found: {input_dir}")
        return {"success": 0, "failed": 0, "errors": []}
    
    # Find audio files
    audio_extensions = ["*.wav", "*.mp3", "*.m4a", "*.aac", "*.flac"]
    audio_files = []
    
    for ext in audio_extensions:
        pattern = f"**/{ext}" if recursive else ext
        audio_files.extend(glob.glob(os.path.join(input_dir, pattern), recursive=recursive))
    
    if not audio_files:
        print(f"No audio files found in {input_dir}")
        return {"success": 0, "failed": 0, "errors": []}
    
    print(f"Found {len(audio_files)} audio files to compress:")
    for file in audio_files:
        print(f"  - {file}")
    
    print(f"\nUsing quality preset: {quality}")
    print("="*60)
    
    results = {"success": 0, "failed": 0, "errors": []}
    
    for audio_file in audio_files:
        filename = os.path.basename(audio_file)
        print(f"\nProcessing: {filename}")
        
        # Determine output path
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
            name, ext = os.path.splitext(filename)
            output_file = os.path.join(output_dir, f"{name}_compressed{ext}")
        else:
            name, ext = os.path.splitext(audio_file)
            output_file = f"{name}_compressed{ext}"
        
        if compress_audio(audio_file, output_file, quality=quality):
            results["success"] += 1
        else:
            results["failed"] += 1
            results["errors"].append(filename)
    
    # Print summary
    print("\n" + "="*60)
    print("COMPRESSION SUMMARY")
    print("="*60)
    print(f"✓ Successfully compressed: {results['success']} files")
    print(f"✗ Failed compressions: {results['failed']} files")
    
    if results["errors"]:
        print("\nFailed files:")
        for error_file in results["errors"]:
            print(f"  - {error_file}")
    
    return results


def main():
    """Main function with command line interface."""
    parser = argparse.ArgumentParser(
        description="Compress audio files to reduce file size",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Quality presets:
  low     - 16 kHz, mono, ~70-80% size reduction
  medium  - 22.05 kHz, mono, ~50-60% size reduction  
  high    - 44.1 kHz, stereo, ~20-30% size reduction

Examples:
  python compress_audio.py file.wav                    # Compress with medium quality
  python compress_audio.py file.wav --quality low      # Maximum compression
  python compress_audio.py file.wav --sample-rate 16000 --channels 1  # Custom settings
  python compress_audio.py --dir ./audio --quality low # Compress all files in directory
        """
    )
    
    parser.add_argument("input", nargs="?", help="Input audio file or directory")
    parser.add_argument("output", nargs="?", help="Output file or directory")
    parser.add_argument("--quality", "-q", choices=["low", "medium", "high"], 
                       default="medium", help="Compression quality preset")
    parser.add_argument("--sample-rate", "-sr", type=int, 
                       help="Target sample rate in Hz")
    parser.add_argument("--channels", "-ch", type=int, choices=[1, 2],
                       help="Number of channels (1=mono, 2=stereo)")
    parser.add_argument("--dir", "-d", action="store_true",
                       help="Process directory instead of single file")
    parser.add_argument("--recursive", "-r", action="store_true",
                       help="Search subdirectories recursively")
    parser.add_argument("--info", "-i", action="store_true",
                       help="Show file information without compressing")
    
    args = parser.parse_args()
    
    if not args.input:
        parser.print_help()
        return
    
    if args.info:
        # Just show file information
        info = get_audio_info(args.input)
        if info:
            print(f"Audio file information for: {args.input}")
            print(f"  Size: {info['file_size_mb']:.2f} MB")
            print(f"  Duration: {info['duration_seconds']:.2f} seconds")
            print(f"  Sample rate: {info['sample_rate']} Hz")
            print(f"  Channels: {info['channels']}")
            print(f"  Bit rate: {info['bit_rate']/1000:.0f} kbps")
        return
    
    if args.dir:
        # Directory compression
        compress_directory(args.input, args.output, args.quality, args.recursive)
    else:
        # Single file compression
        compress_audio(args.input, args.output, 
                      sample_rate=args.sample_rate, 
                      channels=args.channels,
                      quality=args.quality)


if __name__ == "__main__":
    main()
