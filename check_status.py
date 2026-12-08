import argparse
from services.job_manager import JobManager

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--queue-instagram', type=int, metavar='JOB_ID')
    parser.add_argument('--retry', nargs=2, metavar=('PLATFORM', 'JOB_ID'))
    args = parser.parse_args()
    manager = JobManager()
    if args.queue_instagram is not None:
        print('Queued:', manager.queue_backfill(args.queue_instagram))
    if args.retry:
        print('Queued:', manager.retry_platform(int(args.retry[1]), args.retry[0]))
    for job in manager.get_all_jobs():
        print(f"{job['id']} | {job['status']} | {job['topic']}")
        for platform in ('youtube', 'instagram'):
            print(f"  {platform}: {job[f'{platform}_status']} | ID: {job[f'{platform}_id'] or '-'}")
            if job[f'{platform}_error']:
                print(f"  Error: {job[f'{platform}_error']}")
        if job['youtube_id']:
            print('  https://www.youtube.com/shorts/' + job['youtube_id'])
        if job['instagram_container_id']:
            print('  Instagram container:', job['instagram_container_id'])
        if job['error']:
            print('  Job error:', job['error'])
