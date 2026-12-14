from services.publishing_safety import PublishingBlocked, IndividualMediaError

import os
import json
import time
import traceback

from pathlib import Path

from dotenv import load_dotenv

from config import Config

from services.media_service import MediaRateLimitError

from flows.video_flow import VideoGenerationFlow

from services.job_manager import JobManager

from publishers.youtube import YouTubePublisher
from publishers.instagram import InstagramPublisher


load_dotenv(override=True)
from services.restrictions import apply, reserve_generation, GenerationBlocked, local_timestamp
apply()


class BatchVideoRunner:

    def __init__(self):

        policy = apply()
        self.topics_file = Path("topics.txt")

        self.job_manager = JobManager()

        self.publisher = None

        self.duration = int(
            os.getenv("BATCH_VIDEO_DURATION", "25")
        )

        self.video_format = os.getenv(
            "BATCH_VIDEO_FORMAT",
            "reels"
        )

        self.style = os.getenv(
            "BATCH_VIDEO_STYLE",
            "documentary"
        )

        self.interval = int(
            os.getenv("BATCH_INTERVAL_SECONDS", "60")
        )

        self.idle_interval = int(
            os.getenv("BATCH_IDLE_SECONDS", "300")
        )

        self.auto_publish = policy["YOUTUBE_PUBLISH_ALLOWED"]
        self.instagram_auto_publish = policy["INSTAGRAM_PUBLISH_ALLOWED"]
        print("Publishing destinations:", ", ".join(p for p, enabled in (("YouTube", self.auto_publish), ("Instagram", self.instagram_auto_publish)) if enabled) or "none (local generation only)", flush=True)
        self.configure_video()

    def configure_video(self):

        if not 20 <= self.duration <= 25:
            raise ValueError(
                f"Expected target duration of 20–25 seconds, "
                f"but configured duration is {self.duration}"
            )

        Config.VIDEO_WIDTH, Config.VIDEO_HEIGHT = (1920,1080) if os.getenv('VIDEO_ASPECT_RATIO')=='16:9' else (1080,1920)
        Config.VIDEO_LANGUAGE = os.getenv('VIDEO_LANGUAGE','Hindi')
        Config.VIDEO_FPS = 30
        Config.VIDEO_DURATION = self.duration
        Config.VIDEO_STYLE = self.style

        print("\n===== VIDEO CONFIGURATION =====")
        print(f"Duration: {self.duration} seconds")
        print(f"Resolution: {Config.VIDEO_WIDTH}x{Config.VIDEO_HEIGHT}; Language: {Config.VIDEO_LANGUAGE}")
        print("Format:", os.getenv('VIDEO_ASPECT_RATIO','9:16'))
        print("===============================")


    def load_topics(self):

        if not self.topics_file.exists():

            raise FileNotFoundError(
                "topics.txt does not exist"
            )

        topics = self.topics_file.read_text(
            encoding="utf-8-sig"
        ).splitlines()

        for topic in topics:

            topic = topic.strip()

            if topic and not topic.startswith("#"):

                self.job_manager.add_topic(topic)


    def generate_video(self, topic):

        print(f"\nGenerating video: {topic}")

        flow = VideoGenerationFlow()

        flow.kickoff(
            inputs={
                "topic": topic,
                "duration": self.duration,
                "publish": False
            }
        )

        if not flow.state.quality_passed:

            raise RuntimeError(
                "Video quality validation failed"
            )

        video_path = Path(
            flow.state.final_video
        ).resolve()

        if not video_path.is_file():

            raise FileNotFoundError(video_path)

        return str(video_path)


    def metadata(self, topic, video_path):
        plan_file = Path(video_path).parent / 'video_plan.json'
        plan = json.loads(plan_file.read_text(encoding='utf-8')) if plan_file.exists() else {}
        title = plan.get('title') or topic
        hashtags = list(dict.fromkeys(plan.get('hashtags') or []))
        description = (plan.get('description') or topic) + '\n\n' + ' '.join(hashtags)
        if not Path(video_path).parent.parent.name.startswith('reels_'):
            description += '\n\nयह वीडियो AI की सहायता से तैयार किया गया है।'
        return title, description, [tag.lstrip('#') for tag in hashtags]

    def publish_platform(self, job, platform, video_path, metadata):
        job_id = job['id']
        if job[f'{platform}_status'] != 'PENDING' or job[f'{platform}_id']:
            return
        from services.publishing_safety import platform_hold
        hold = platform_hold(platform)
        if hold:
            return
        started = False
        publisher = None
        try:
            title, description, tags = metadata
            if platform == 'youtube':
                if self.publisher is None:
                    self.publisher = YouTubePublisher()
                publisher = self.publisher
            else:
                publisher = InstagramPublisher()
                publisher.verify_account()
            if not self.job_manager.claim_platform(job_id, platform):
                return
            started = True
            if platform == 'youtube':
                media_id = publisher.upload(video_file=video_path, title=title, description=description, tags=tags)
            else:
                media_id = publisher.upload(video_file=video_path, caption=description, on_container_created=lambda cid: self.job_manager.set_platform(job_id, 'instagram', 'UPLOADING', container_id=cid))
            if not media_id:
                raise RuntimeError('Publisher returned no media ID')
            self.job_manager.set_platform(job_id, platform, 'COMPLETED', media_id=str(media_id))
        except IndividualMediaError as error:
            self.job_manager.set_platform(job_id, platform, 'UPLOAD_REVIEW', error=str(error))
            print(f'{platform} individual media failure; excluded from automatic retries: {error}', flush=True)
        except PublishingBlocked as error:
            self.job_manager.set_platform(job_id, platform, 'UPLOAD_REVIEW' if 'already attempted' in str(error) else 'PENDING', error=str(error))
            print(f'{platform} safety hold: {error}')
        except Exception as error:
            message = str(error)
            for key in ('INSTAGRAM_ACCESS_TOKEN', 'ANTHROPIC_API_KEY', 'ELEVENLABS_API_KEY', 'PIXABAY_API_KEY'):
                secret = os.getenv(key)
                if secret:
                    message = message.replace(secret, '[REDACTED]')
            self.job_manager.set_platform(job_id, platform, 'UPLOAD_REVIEW' if started else 'FAILED', error=message)
            print(f'{platform} failed: {message}')
        finally:
            if platform == 'instagram' and publisher is not None:
                publisher.close()

    def process_job(self, job, generate_only=False, only_platform=None):
        job_id, topic = job['id'], job['topic']
        video_path = job['video_path']
        print(f'\nJOB {job_id}: {topic}')
        try:
            if not video_path or not Path(video_path).is_file():
                if video_path or job['youtube_id'] or job['instagram_id']:
                    raise FileNotFoundError('Previously generated video missing; restore it before retrying')
                reserve_generation()
                self.job_manager.update_status(job_id, 'PROCESSING')
                video_path = self.generate_video(topic)
                self.job_manager.update_status(job_id, 'GENERATED', video_path=video_path)
            # Also validate reused files, preventing accidental five-minute uploads.
            import subprocess
            probe = subprocess.run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(video_path)], capture_output=True, text=True, check=True, timeout=60)
            info = json.loads(probe.stdout)
            duration = float(info['format']['duration'])
            video = next(s for s in info['streams'] if s['codec_type']=='video')
            max_duration = 100 if Path(video_path).parent.name.startswith("animation_") else 61 if Path(video_path).parent.parent.name.startswith("reels_") else 300 if Path(video_path).parent.name.startswith("custom_") else 35
            if not 15 <= duration <= max_duration or (video['width'],video['height']) not in ((1080,1920),(1920,1080)):
                raise ValueError(f'Expected 15–{max_duration}-second Full HD video; found {duration:.2f}s, {video["width"]}x{video["height"]}')
            metadata = self.metadata(topic, video_path)
        except GenerationBlocked as error:
            print(str(error), flush=True)
            return error.retry_at
        except MediaRateLimitError as error:
            self.job_manager.update_status(job_id, 'PENDING', error=str(error))
            time.sleep(error.retry_after)
            return
        except Exception as error:
            self.job_manager.update_status(job_id, 'FAILED', error=str(error))
            print(f'Generation/validation failed: {error}')
            return
        platforms = [p for p, enabled in [('youtube', self.auto_publish), ('instagram', self.instagram_auto_publish)] if enabled]
        if generate_only:
            self.job_manager.update_status(job_id, 'GENERATED' if platforms else 'LOCAL_COMPLETED', video_path=video_path)
            print(f'Job {job_id}: generated and queued; publishing deferred', flush=True)
            return
        for platform in platforms:
            if only_platform and platform != only_platform:
                continue
            self.publish_platform(self.job_manager.get_job(job_id), platform, video_path, metadata)
        job = self.job_manager.get_job(job_id)
        states = [job[f'{p}_status'] for p in platforms]
        status = 'LOCAL_COMPLETED' if not states else 'COMPLETED' if all(x=='COMPLETED' for x in states) else 'PARTIAL'
        self.job_manager.update_status(job_id, status, video_path=video_path)
        print(f'Job {job_id}: {status}; YouTube={job["youtube_status"]}; Instagram={job["instagram_status"]}')

    def run(self):

        print("=" * 60)
        print("AUTONOMOUS AI VIDEO GENERATOR")
        print("=" * 60)

        print(f"Duration: {self.duration} seconds")
        print(f"Format: {self.video_format}")
        print(f"Style: {self.style}")
        print(f"YouTube auto publish: {self.auto_publish}")
        print(f"Instagram auto publish: {self.instagram_auto_publish}")

        self.job_manager.recover_interrupted_jobs()

        while True:

            self.load_topics()

            job = self.job_manager.get_next_job()

            if job is None:

                print(
                    "No pending topics. "
                    "Waiting for new topics..."
                )

                time.sleep(self.idle_interval)

                continue

            retry_at = self.process_job(job)
            delay = max(self.interval, (retry_at or 0)-time.time())
            print(f'Next attempt: {local_timestamp(time.time()+delay)}',flush=True)

            print(
                f"Waiting {delay:.0f} seconds "
                "before the next video..."
            )

            time.sleep(delay)


if __name__ == "__main__":

    try:

        runner = BatchVideoRunner()

        runner.run()

    except KeyboardInterrupt:

        print("\nBatch processing stopped.")
