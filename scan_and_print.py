"""
Scan and Print - 3D Scanner Data Processing and Visualization

This Python script communicates with the ESP32-based 3D scanner hardware to:
1. Receive raw distance measurements from the ultrasonic sensor
2. Perform calibration scan (background/empty space reference)
3. Capture object scan with servo positioning
4. Compare scans to detect object presence and extract 3D points
5. Generate 3D point cloud visualization

Communication Protocol:
- Serial: COM3 @ 115200 baud
- ESP32 sends distance data as: "angle_s1,angle_s2,distance"
- Python controls scanning phases with START/STOP commands

Output:
- CSV files with raw and processed scan data
- Matplotlib 3D point cloud visualization
"""

import serial
import time
import csv
import math
import statistics
from datetime import datetime

import matplotlib.pyplot as plt
from matplotlib.patches import Polygon


# =========================
# SERIAL COMMUNICATION CONFIG
# =========================

# Serial port for ESP32 connection
PORT = "COM3"
# Baud rate must match ESP32 configuration
BAUD = 115200


# =========================
# SCANNING ANGLE CONFIGURATION
# =========================

# S1 (horizontal/pan) servo angle range and step size
S1_START = 50
S1_END = 140
S1_STEP = 5

# S2 (vertical/tilt) servo angle range and step size
S2_START = 50
S2_END = 120
S2_STEP = 5

# Number of times to repeat each scan phase for statistical analysis
SCAN_REPEAT_COUNT = 3


# =========================
# DISTANCE FILTER CONFIGURATION
# =========================

# Minimum valid distance reading (cm) - filters out sensor noise
MIN_VALID = 2
# Maximum valid distance reading (cm) - ignores out-of-range readings
MAX_VALID = 80

# Depth difference threshold (cm) to identify objects
# If calibration_distance - object_distance > threshold, pixel contains object
OBJECT_THRESHOLD = 8


# =========================
# MATRIX DIMENSIONS
# =========================
# Pre-calculated matrix sizes based on angle ranges and step sizes

S1_STEPS = ((S1_END - S1_START) // S1_STEP) + 1
S2_STEPS = ((S2_END - S2_START) // S2_STEP) + 1


# =========================
# UTILITY FUNCTIONS
# =========================

def timestamp():
    """Generate ISO timestamp string for file naming"""
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def is_valid(distance):
    """Check if distance reading is within valid range"""
    return MIN_VALID <= distance <= MAX_VALID


def angle_to_index_s1(angle):
    """Convert S1 servo angle to matrix row index"""
    return (angle - S1_START) // S1_STEP


def angle_to_index_s2(angle):
    """Convert S2 servo angle to matrix column index"""
    return (angle - S2_START) // S2_STEP


def index_to_angle_s1(index):
    """Convert S1 matrix row index back to servo angle"""
    return S1_START + (index * S1_STEP)


def index_to_angle_s2(index):
    """Convert S2 matrix column index back to servo angle"""
    return S2_START + (index * S2_STEP)


def create_empty_matrix(default=-1):
    """
    Create empty 2D matrix for storing distance measurements
    
    Returns:
        2D list with dimensions [S1_STEPS][S2_STEPS]
        Each cell initialized to default value (-1 means invalid/unmeasured)
    """
    return [
        [default for _ in range(S2_STEPS)]
        for _ in range(S1_STEPS)
    ]


def polar_to_cartesian(theta_deg, phi_deg, r):
    """
    Convert spherical coordinates to Cartesian coordinates
    
    Spherical coordinate system:
    - Origin at sensor
    - theta (θ): Horizontal angle from reference (S1 servo position)
    - phi (φ): Vertical angle from horizontal plane (S2 servo position)
    - r: Distance from origin (sensor to object)
    
    Cartesian mapping:
    - x-axis: Left-Right (positive = right)
    - y-axis: Forward-Backward (positive = forward)
    - z-axis: Up-Down (positive = up)
    
    Mathematical formula:
    x = r × cos(φ) × cos(θ)    [lateral position with height factor]
    y = r × cos(φ) × sin(θ)    [depth position with height factor]
    z = r × sin(φ)             [vertical position]
    
    The cos(φ) factor appears in x,y because vertical angle reduces
    the horizontal distance component (projection onto horizontal plane).
    
    Args:
        theta_deg: Horizontal angle in degrees (S1 servo angle, range 50-140°)
        phi_deg: Vertical angle in degrees (S2 servo angle, range 50-120°)
        r: Distance in centimeters from origin (sensor distance)
    
    Returns:
        Tuple (x, y, z) representing 3D Cartesian coordinates in cm
    """
    # Convert degrees to radians for trigonometric functions
    theta = math.radians(theta_deg)
    phi = math.radians(phi_deg)

    # Calculate 3D coordinates using spherical-to-Cartesian transformation
    x = r * math.cos(phi) * math.cos(theta)
    y = r * math.cos(phi) * math.sin(theta)
    z = r * math.sin(phi)

    return x, y, z


# =========================
# CSV FILE OPERATIONS
# =========================

def save_scan_csv(filename, rows):
    """
    Save raw scan data to CSV file
    
    CSV Format:
    S1_Angle, S2_Angle, Distance
    50, 50, 45.23
    50, 55, 42.15
    ...
    
    Each row represents one measurement at a specific servo angle pair.
    Used for debugging and verifying raw sensor data before processing.
    """
    with open(filename, "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow([
            "S1_Angle",
            "S2_Angle",
            "Distance"
        ])
        writer.writerows(rows)

    print(f"Saved: {filename}")


def save_matrix_csv(filename, matrix):
    """
    Convert 2D distance matrix to CSV format and save
    Converts matrix indices back to servo angles
    """
    rows = []

    for i in range(S1_STEPS):
        for j in range(S2_STEPS):
            s1 = index_to_angle_s1(i)
            s2 = index_to_angle_s2(j)
            rows.append([
                s1,
                s2,
                matrix[i][j]
            ])

    save_scan_csv(filename, rows)


def save_output_csv(filename, rows):
    """
    Save processed output with 3D coordinates
    
    Format: S1_Angle, S2_Angle, Calibration_Distance, Object_Distance, 
            Delta, X, Y, Z
    """
    with open(filename, "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow([
            "S1_Angle",
            "S2_Angle",
            "Calibration_Distance",
            "Object_Distance",
            "Delta",
            "X",
            "Y",
            "Z"
        ])
        writer.writerows(rows)

    print(f"Saved: {filename}")


# =========================
# SERIAL COMMUNICATION
# =========================

def wait_ready(ser):
    """
    Wait for ESP32 to send READY signal
    Displays all serial output during this phase for debugging
    """
    print("\nWaiting READY...\n")

    while True:
        line = ser.readline().decode(errors="ignore").strip()

        if line:
            print(line)

        if line == "READY":
            break


def receive_single_scan(ser, scan_name):
    """
    Receive a complete scan from ESP32
    
    Protocol:
    1. Wait for READY from ESP32
    2. Send START command
    3. Receive RAW_START marker
    4. Collect distance data: "angle_s1,angle_s2,distance"
    5. Receive RAW_END marker
    
    Args:
        ser: Serial port object
        scan_name: Name for this scan (used in filenames)
    
    Returns:
        2D matrix containing distance measurements at each angle position
    """
    wait_ready(ser)

    print(f"\nStarting {scan_name}...\n")

    # Send START command to ESP32
    ser.write(b"START\n")

    recording = False
    matrix = create_empty_matrix()
    raw_rows = []

    while True:
        line = ser.readline().decode(errors="ignore").strip()

        if not line:
            continue

        print(line)

        # Scan data begins
        if line == "RAW_START":
            recording = True
            continue

        # Scan data ends
        if line == "RAW_END":
            break

        # Parse distance measurement
        if recording:
            try:
                s1, s2, dist = line.split(",")
                s1 = int(s1)
                s2 = int(s2)
                dist = float(dist)

                raw_rows.append([s1, s2, dist])

                # Store in matrix using angle indices
                i = angle_to_index_s1(s1)
                j = angle_to_index_s2(s2)
                matrix[i][j] = dist

            except:
                # Skip malformed data lines
                pass

    # Save raw scan data to file
    filename = f"{scan_name}_{timestamp()}.csv"
    save_scan_csv(filename, raw_rows)

    return matrix


# =========================
# STATISTICAL PROCESSING - MEDIAN
# =========================

def median_distance(values):
    """
    Calculate median of valid distance readings
    Filters out invalid readings before computing median
    
    Returns:
        Median value rounded to 2 decimals, or -1 if no valid readings
    """
    valid_values = [
        value for value in values
        if is_valid(value)
    ]

    if len(valid_values) == 0:
        return -1

    return round(statistics.median(valid_values), 2)


def create_median_matrix(scan_matrices):
    """
    Combine multiple scan matrices by computing median at each position
    Improves reliability by reducing measurement noise
    
    Args:
        scan_matrices: List of 2D distance matrices from separate scans
    
    Returns:
        Single 2D matrix with median values
    """
    result = create_empty_matrix()

    for i in range(S1_STEPS):
        for j in range(S2_STEPS):
            # Collect measurements from all scans at this position
            values = [
                matrix[i][j]
                for matrix in scan_matrices
            ]
            # Compute median
            result[i][j] = median_distance(values)

    return result


def collect_phase(ser, phase_name):
    """
    Execute a scanning phase (calibration or object)
    
    Performs SCAN_REPEAT_COUNT independent scans and computes median
    
    Args:
        ser: Serial port object
        phase_name: "calibration" or "object"
    
    Returns:
        2D matrix with median distance measurements
    """
    print(f"\n========== {phase_name.upper()} PHASE ==========\n")

    matrices = []

    # Collect multiple scans
    for scan_index in range(1, SCAN_REPEAT_COUNT + 1):
        scan_name = f"{phase_name}_scan_{scan_index}"
        matrix = receive_single_scan(ser, scan_name)
        matrices.append(matrix)

    # Compute median across all scans
    median_matrix = create_median_matrix(matrices)

    # Save processed phase data
    output_name = f"{phase_name}.csv"
    save_matrix_csv(output_name, median_matrix)

    return median_matrix


# =========================
# OUTPUT PROCESSING
# =========================

def process_output(calibration_matrix, object_matrix):
    """
    Compare calibration and object scans to extract 3D points
    
    Algorithm:
    1. For each pixel, compute delta = calibration_distance - object_distance
    2. If delta > OBJECT_THRESHOLD, pixel contains object
    3. Convert spherical coordinates (angle, angle, distance) to Cartesian
    4. Generate ASCII visualization showing object intensity
    
    Args:
        calibration_matrix: Distance measurements with empty scene
        object_matrix: Distance measurements with object present
    
    Returns:
        Tuple: (points_x, points_y, points_z, fill_groups)
        - points_x/y/z: Lists of 3D coordinates for all detected object points
        - fill_groups: Dictionary grouping points by S1 angle for 3D reconstruction
    """
    output_rows = []
    points_x = []
    points_y = []
    points_z = []

    # fill_groups[s1_angle] = list of (x,y,z) points at that angle
    fill_groups = {}

    print("\n========== STABLE OBJECT MAP ==========\n")

    # ASCII visualization using different characters for object intensity
    for i in range(S1_STEPS):
        row = ""

        for j in range(S2_STEPS):
            s1 = index_to_angle_s1(i)
            s2 = index_to_angle_s2(j)

            cal_dist = calibration_matrix[i][j]
            obj_dist = object_matrix[i][j]

            # Skip invalid readings
            if not is_valid(cal_dist) or not is_valid(obj_dist):
                row += " "
                continue

            # Compute depth delta
            delta = cal_dist - obj_dist

            # No object detected at this pixel
            if delta < OBJECT_THRESHOLD:
                row += "."
                continue

            # Convert to 3D Cartesian coordinates
            x, y, z = polar_to_cartesian(s1, s2, obj_dist)

            # Store 3D point
            points_x.append(x)
            points_y.append(y)
            points_z.append(z)

            # Group points by horizontal angle for reconstruction
            if s1 not in fill_groups:
                fill_groups[s1] = []
            fill_groups[s1].append((x, y, z))

            # Record output row
            output_rows.append([
                s1,
                s2,
                round(cal_dist, 2),
                round(obj_dist, 2),
                round(delta, 2),
                round(x, 2),
                round(y, 2),
                round(z, 2)
            ])

            # ASCII intensity visualization based on delta (depth difference)
            # Characters represent how strong the object detection is:
            # "." = Background (delta < OBJECT_THRESHOLD) - no object
            # "-" = Weak detection (8 ≤ delta ≤ 15 cm) - thin objects/edges
            # "+" = Medium detection (15 < delta ≤ 25 cm) - regular surface
            # "#" = Strong detection (25 < delta ≤ 40 cm) - solid objects
            # "@" = Very strong detection (delta > 40 cm) - very close/thick objects
            # " " = Invalid reading - signal lost or out of range
            if delta > 40:
                row += "@"
            elif delta > 25:
                row += "#"
            elif delta > 15:
                row += "+"
            else:
                row += "-"

        print(row)

    # Save processed output data
    output_filename = f"output_{timestamp()}.csv"
    save_output_csv(output_filename, output_rows)

    print(f"\nPoint count: {len(points_x)}")

    return (
        points_x,
        points_y,
        points_z,
        fill_groups
    )


def draw_complete_graph(ax, points_x, points_y):
    """
    Draw complete graph connecting all points
    Shows all pairwise connections (for visualization purposes)
    
    Args:
        ax: Matplotlib axis object
        points_x: X coordinates of points
        points_y: Y coordinates of points
    """
    points = list(zip(points_x, points_y))

    if len(points) < 2:
        return

    # Draw all edges between points
    for i in range(len(points)):
        x1, y1 = points[i]
        for j in range(i + 1, len(points)):
            x2, y2 = points[j]
            ax.plot(
                [x1, x2],
                [y1, y2],
                linewidth=0.6,
                alpha=0.18
            )


# =========================
# 3D RECONSTRUCTION - FILLED SURFACE MAP
# =========================

def draw_filled_map(ax, fill_groups, axis_a=0, axis_b=1):
    """
    Draw filled 3D surface by connecting object points in adjacent angles
    
    Surface reconstruction algorithm:
    1. Group all detected points by their S1 angle (servo position)
    2. For each angle group, find the topmost and bottommost points
       (these form the outline of the object surface at that angle)
    3. Connect these outline points with vertical lines (surface edges)
    4. For each pair of adjacent angles, create polygons (quadrilaterals)
       by connecting the outlines - this "fills" the surface
    
    Projection explanation:
    - axis_a and axis_b select which 2 of the 3 dimensions (x,y,z) to display
    - axis_a=0, axis_b=1 shows the X-Y plane (top-down view)
    - axis_a=0, axis_b=2 shows the X-Z plane (side view)
    - axis_a=1, axis_b=2 shows the Y-Z plane (front view)
    
    Example: For X-Y projection (axis_a=0, axis_b=1):
    - Sort points by Y coordinate (axis_b=1)
    - Min/Max Y points form the front and back edges
    - Polygon connects: front_left → front_right → back_right → back_left
    
    This creates a mesh that visually represents the scanned object surface.
    
    Args:
        ax: Matplotlib axis object (2D or 3D)
        fill_groups: Dictionary mapping S1_angle → [(x,y,z), (x,y,z), ...]
                    Contains all detected points grouped by horizontal angle
        axis_a: First projection axis (0=x, 1=y, 2=z)
        axis_b: Second projection axis for 2D visualization
    """
    sorted_keys = sorted(fill_groups.keys())

    # Draw surface edges for each angle (vertical lines connecting top to bottom)
    for s1 in sorted_keys:
        points = fill_groups[s1]

        if len(points) < 2:
            continue

        # Project 3D points to 2D by extracting only the two selected axes
        projected_points = [
            (point[axis_a], point[axis_b])
            for point in points
        ]

        # Sort by second axis (axis_b) to find extreme points
        # This identifies the "top" and "bottom" of the object at this angle
        projected_points = sorted(
            projected_points,
            key=lambda p: p[1]
        )

        # Get the boundary points (min and max along axis_b)
        min_point = projected_points[0]   # Lowest point at this angle
        max_point = projected_points[-1]  # Highest point at this angle

        # Draw a thick line connecting top to bottom - this is the surface outline
        # at this servo angle position
        ax.plot(
            [min_point[0], max_point[0]],
            [min_point[1], max_point[1]],
            linewidth=6,
            alpha=0.35
        )

    # Draw filled polygons between adjacent angle groups to create continuous surface
    for i in range(len(sorted_keys) - 1):
        s1_a = sorted_keys[i]      # Current angle
        s1_b = sorted_keys[i + 1]  # Next angle

        points_a = fill_groups[s1_a]
        points_b = fill_groups[s1_b]

        if len(points_a) < 2 or len(points_b) < 2:
            continue

        # Project 3D points to 2D
        points_a = [
            (point[axis_a], point[axis_b])
            for point in points_a
        ]
        points_b = [
            (point[axis_a], point[axis_b])
            for point in points_b
        ]

        # Sort by axis_b to find min/max points for each angle
        points_a = sorted(points_a, key=lambda p: p[1])
        points_b = sorted(points_b, key=lambda p: p[1])

        # Extract the boundary points (outline) at each angle
        a_min = points_a[0]   # Min at angle A
        a_max = points_a[-1]  # Max at angle A
        b_min = points_b[0]   # Min at angle B
        b_max = points_b[-1]  # Max at angle B

        # Create a quadrilateral polygon by connecting the outlines
        # This forms one "strip" of the surface mesh
        polygon_points = [
            a_min,  # Bottom-left corner (angle A, minimum)
            a_max,  # Top-left corner (angle A, maximum)
            b_max,  # Top-right corner (angle B, maximum)
            b_min   # Bottom-right corner (angle B, minimum)
        ]

        # Draw the polygon on the plot
        polygon = Polygon(
            polygon_points,
            closed=True,
            alpha=0.25  # Semi-transparent for layered visualization
        )

        ax.add_patch(polygon)


# =========================
# VISUALIZATION - PLOT RESULTS
# =========================

def plot_results(
    points_x,
    points_y,
    points_z,
    fill_groups
):
    """
    Generate visualization plots of 3D scan data
    
    Creates two separate matplotlib figures:
    
    FIGURE 1: 3D Point Cloud Scatter Plot
    - Shows all detected object surface points in 3D space
    - Allows interactive rotation, zooming, and panning with matplotlib tools
    - Useful for understanding the overall 3D shape and distribution
    - Each point represents a distance measurement at specific servo angles
    
    FIGURE 2: 2D Projection with Complete Graph
    - Projects 3D points onto X-Y plane (top-down view)
    - Draws edges connecting ALL points to ALL other points
    - Creates a complete graph structure showing point relationships
    - Very dense for many points (visualizes connectivity)
    - Useful for identifying object outline and topology
    
    Why two figures?
    - 3D scatter: Best for understanding overall shape
    - 2D graph: Best for seeing detailed connectivity and boundaries
    - Together: Complementary views of the same 3D data
    
    Args:
        points_x/y/z: Lists of 3D point coordinates from process_output()
        fill_groups: Grouped points by angle (unused in current implementation,
                     could be used for surface reconstruction visualization)
    """
    if len(points_x) == 0:
        print("No object points found.")
        return

    # =========================
    # FIGURE 1 - 3D POINT CLOUD
    # =========================
    # Create 3D plot showing the scanned object as a point cloud
    fig = plt.figure(figsize=(9, 7))
    ax = fig.add_subplot(111, projection="3d")

    # Scatter plot of all detected points
    ax.scatter(
        points_x,
        points_y,
        points_z
    )

    ax.set_title("Object 3D Point Cloud")
    ax.set_xlabel("X")
    ax.set_ylabel("Y")
    ax.set_zlabel("Z")

    # =========================
    # FIGURE 2 - COMPLETE GRAPH X-Y
    # =========================
    # Create 2D projection showing point connectivity
    # This helps visualize the object boundary and structure
    fig6, ax6 = plt.subplots(figsize=(8, 8))

    point_count = len(points_x)

    # Draw edges connecting every pair of points (complete graph)
    # This creates a dense web showing all point relationships
    for i in range(point_count):
        for j in range(i + 1, point_count):
            ax6.plot(
                [points_x[i], points_x[j]],
                [points_y[i], points_y[j]],
                linewidth=1,
                alpha=0.12  # Low alpha to reduce visual clutter
            )

    # Overlay scatter plot of points on top of edges
    ax6.scatter(
        points_x,
        points_y,
        s=12
    )

    ax6.set_title("Complete Graph Reconstruction - X-Y")
    ax6.set_xlabel("X")
    ax6.set_ylabel("Y")
    ax6.axis("equal")  # Maintain aspect ratio for accurate visualization
    ax6.grid(True)

    plt.show()


# =========================
# MAIN PROGRAM
# =========================

def main():
    """
    Main program flow:
    1. Initialize serial connection to ESP32
    2. Run calibration scan (reference/background)
    3. Prompt user to place object
    4. Run object scan
    5. Process and compare scans
    6. Generate 3D visualization
    """
    print("SCRIPT STARTED")

    # Initialize serial connection
    ser = serial.Serial(
        PORT,
        BAUD,
        timeout=1
    )

    time.sleep(2)

    try:
        # =========================
        # PHASE 1: CALIBRATION SCAN
        # =========================
        # Scan empty scene to establish baseline distance measurements
        # Repeated 3 times and median-filtered for noise reduction
        # Creates reference for detecting objects later
        calibration_matrix = collect_phase(
            ser,
            "calibration"
        )

        # Prompt user to position the object
        # This is the critical step - object must be placed before this returns
        input("\nPlace object and press ENTER...")

        # =========================
        # PHASE 2: OBJECT SCAN
        # =========================
        # Scan with object present using identical servo positions
        # Compare with calibration to detect object presence
        object_matrix = collect_phase(
            ser,
            "object"
        )

        # =========================
        # PHASE 3: PROCESS OUTPUT
        # =========================
        # Compare calibration vs object scans:
        # - Calculate depth delta (cal_dist - obj_dist)
        # - Extract points where delta > threshold
        # - Convert spherical to Cartesian coordinates
        # - Group points by servo angle for surface reconstruction
        (
            points_x,
            points_y,
            points_z,
            fill_groups

        ) = process_output(
            calibration_matrix,
            object_matrix
        )

        # =========================
        # PHASE 4: VISUALIZE
        # =========================
        # Display interactive 3D visualizations:
        # 1. 3D scatter plot - point cloud view
        # 2. 2D complete graph - connectivity and boundary visualization
        plot_results(
            points_x,
            points_y,
            points_z,
            fill_groups
        )

    finally:
        # Ensure serial connection is properly closed even if error occurs
        # This prevents port from being locked on next run
        ser.close()
        print("\nSerial closed.")


if __name__ == "__main__":
    main()
