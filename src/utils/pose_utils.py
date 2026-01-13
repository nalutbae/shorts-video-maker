
import cv2
import mediapipe as mp
import numpy as np

mp_pose = mp.solutions.pose


class PoseEstimator:
    def __init__(self, model_complexity: int = 1):
        self.pose = mp_pose.Pose(
            static_image_mode=False,
            model_complexity=model_complexity,
            smooth_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )

    def detect_pose(self, frame: np.ndarray) -> mp_pose.Pose | None:
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.pose.process(rgb_frame)
        return results

    def get_face_position(
        self, pose_result: mp_pose.Pose
    ) -> tuple[float, float] | None:
        if not pose_result.pose_landmarks:
            return None
        nose = pose_result.pose_landmarks.landmark[0]
        return (nose.x, nose.y)

    def get_body_bbox(
        self, frame_shape: tuple[int, int], pose_result: mp_pose.Pose
    ) -> tuple[int, int, int, int] | None:
        if not pose_result.pose_landmarks:
            return None

        height, width = frame_shape[:2]
        landmarks = pose_result.pose_landmarks.landmark

        x_coords = [lm.x * width for lm in landmarks]
        y_coords = [lm.y * height for lm in landmarks]

        x_min, x_max = int(min(x_coords)), int(max(x_coords))
        y_min, y_max = int(min(y_coords)), int(max(y_coords))

        return (x_min, y_min, x_max - x_min, y_max - y_min)

    def get_full_body_height(
        self, pose_result: mp_pose.Pose, frame_shape: tuple[int, int]
    ) -> float:
        if not pose_result.pose_landmarks:
            return 0.0

        height, width = frame_shape[:2]
        landmarks = pose_result.pose_landmarks.landmark

        top_y = min(lm.y for lm in landmarks) * height
        bottom_y = max(lm.y for lm in landmarks) * height

        return bottom_y - top_y

    def is_full_body_visible(
        self, pose_result: mp_pose.Pose, frame_shape: tuple[int, int]
    ) -> bool:
        if not pose_result.pose_landmarks:
            return False

        required_landmarks = [11, 12, 23, 24, 27, 28]
        height, width = frame_shape[:2]
        landmarks = pose_result.pose_landmarks.landmark

        for idx in required_landmarks:
            if idx >= len(landmarks):
                continue
            lm = landmarks[idx]
            if lm.visibility < 0.5:
                return False

        return True

    def close(self):
        self.pose.close()
