"""
Pydantic Schemas for Phenom System Telemetry & Hardware Sentinel (Milestone 59.0).
Defines strongly-typed models for:
- Host CPU, RAM, Disk, and NVIDIA RTX 3050 Laptop GPU / VRAM metrics
- Process tree hierarchy, resource rankings, and Win32 IsHungAppWindow detection
- Protected system process safety boundaries and termination requests
- Working set memory compaction requests and reclaimed RAM deltas
"""

from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class CPUInfo(BaseModel):
    """CPU load and physical core architecture."""
    utilization_percent: float = Field(ge=0.0, le=100.0, description="Overall CPU usage percentage")
    core_count_physical: int = Field(default=1, description="Physical CPU cores")
    core_count_logical: int = Field(default=1, description="Logical CPU threads")
    frequency_mhz: float = Field(default=0.0, description="Current CPU frequency in MHz")


class MemoryInfo(BaseModel):
    """Host physical RAM allocation."""
    total_mb: float = Field(description="Total installed RAM in megabytes")
    available_mb: float = Field(description="Available unallocated RAM in megabytes")
    used_mb: float = Field(description="Active RAM consumption in megabytes")
    percent_used: float = Field(ge=0.0, le=100.0, description="RAM utilization percentage")


class DiskInfo(BaseModel):
    """Primary system storage volume."""
    total_gb: float = Field(description="Total disk capacity in gigabytes")
    free_gb: float = Field(description="Free disk space in gigabytes")
    percent_used: float = Field(ge=0.0, le=100.0, description="Disk utilization percentage")


class NvidiaGPUInfo(BaseModel):
    """NVIDIA RTX 3050 Laptop GPU and VRAM hardware metrics."""
    gpu_name: str = Field(description="GPU hardware model")
    gpu_index: int = Field(default=0, description="Device index")
    gpu_utilization_percent: float = Field(default=0.0, ge=0.0, le=100.0, description="Compute engine utilization")
    vram_total_mb: float = Field(description="Total video memory in megabytes")
    vram_used_mb: float = Field(description="Allocated video memory in megabytes")
    vram_free_mb: float = Field(description="Unallocated video memory in megabytes")
    vram_utilization_percent: float = Field(default=0.0, ge=0.0, le=100.0, description="VRAM utilization percentage")
    temperature_celsius: float = Field(default=0.0, description="GPU core temperature in Celsius")
    driver_version: str = Field(default="", description="NVIDIA display driver version")
    is_within_vram_limit: bool = Field(default=True, description="Whether VRAM usage adheres to <= 5.5GB local model constraint")


class HardwareTelemetrySnapshot(BaseModel):
    """Complete host hardware telemetry snapshot."""
    cpu: CPUInfo = Field(description="CPU metrics")
    memory: MemoryInfo = Field(description="RAM metrics")
    disk: DiskInfo = Field(description="Disk metrics")
    gpu: Optional[NvidiaGPUInfo] = Field(default=None, description="NVIDIA GPU telemetry if available")
    timestamp_iso: str = Field(description="Capture timestamp")
    query_latency_ms: float = Field(default=0.0, description="Query execution duration in ms")


class ProcessMetricInfo(BaseModel):
    """Process execution and resource utilization statistics."""
    pid: int = Field(description="Process ID")
    name: str = Field(description="Process executable name (e.g. 'code.exe')")
    cpu_percent: float = Field(default=0.0, description="Process CPU usage percentage")
    memory_mb: float = Field(default=0.0, description="Resident working set memory in MB")
    memory_percent: float = Field(default=0.0, description="Percentage of host RAM")
    status: str = Field(default="running", description="Process execution status")
    is_protected: bool = Field(default=False, description="Whether process is an untouchable OS service")
    is_hung: bool = Field(default=False, description="Whether process has an unresponsive desktop window")


class HungWindowInfo(BaseModel):
    """Information regarding a hung or unresponsive desktop window."""
    hwnd: int = Field(description="Window handle")
    title: str = Field(description="Window caption")
    process_name: str = Field(description="Executable name")
    pid: int = Field(description="Process ID")
    is_hung: bool = Field(default=True, description="Confirmed unresponsive via IsHungAppWindow")


class ProcessTreeSnapshot(BaseModel):
    """Snapshot of active process tree and resource consumers."""
    top_cpu_processes: List[ProcessMetricInfo] = Field(default_factory=list, description="Top CPU consumers")
    top_memory_processes: List[ProcessMetricInfo] = Field(default_factory=list, description="Top memory consumers")
    hung_windows: List[HungWindowInfo] = Field(default_factory=list, description="Detected unresponsive windows")
    total_process_count: int = Field(default=0, description="Total active host processes")
    timestamp_iso: str = Field(description="Capture timestamp")


class ProcessTerminateRequest(BaseModel):
    """Request to safely terminate a runaway or hung desktop application."""
    pid: int = Field(description="Process ID to terminate")
    process_name: Optional[str] = Field(default=None, description="Expected process name for verification")
    force_kill: bool = Field(default=False, description="Whether to bypass graceful WM_CLOSE")
    reason: str = Field(default="Process governance termination", description="Rationale for termination")


class ProcessTerminateResult(BaseModel):
    """Outcome of process termination action."""
    success: bool = Field(description="Whether termination succeeded")
    pid: int = Field(description="Target process ID")
    process_name: str = Field(description="Target process name")
    termination_method: str = Field(description="'GRACEFUL_CLOSE' or 'FORCE_TERMINATE'")
    execution_duration_ms: float = Field(default=0.0, description="Action latency in ms")
    error_message: Optional[str] = Field(default=None, description="Error message if blocked or failed")


class MemoryCompactionRequest(BaseModel):
    """Request to trim working sets and optimize system memory."""
    target_pids: Optional[List[int]] = Field(default=None, description="Optional list of specific PIDs to compact")
    reason: str = Field(default="Pre-inference working set optimization", description="Rationale for compaction")


class MemoryCompactionResult(BaseModel):
    """Outcome of working set memory compaction."""
    success: bool = Field(description="Whether compaction completed")
    memory_before_mb: float = Field(description="Available RAM before compaction")
    memory_after_mb: float = Field(description="Available RAM after compaction")
    reclaimed_mb: float = Field(description="Reclaimed physical memory in megabytes")
    compacted_processes_count: int = Field(default=0, description="Count of processes compacted")
    execution_duration_ms: float = Field(default=0.0, description="Compaction duration in ms")
