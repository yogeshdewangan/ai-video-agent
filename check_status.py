import argparse
import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from services.job_manager import JobManager

PLATFORMS = ('youtube', 'instagram')
IST = timezone(timedelta(hours=5, minutes=30))

def report(manager, period):
    today = datetime.now(IST).date()
    start = today - timedelta(days={'today':0,'yesterday':1,'weekly':6,'monthly':29}[period])
    end = today if period == 'yesterday' else today + timedelta(days=1)
    with manager.connect() as conn:
        rows = conn.execute("SELECT kind,status,COUNT(DISTINCT job_id) FROM job_events WHERE date(occurred_at,'+5 hours','+30 minutes') >= ? AND date(occurred_at,'+5 hours','+30 minutes') < ? GROUP BY kind,status", (str(start),str(end))).fetchall()
    print(f'{period}: {start} to {end - timedelta(days=1)} IST (recorded events only; historical events unavailable)')
    counts = {(r[0],r[1]):r[2] for r in rows}
    for kind in ('generation', *PLATFORMS):
        print(kind, 'completed:',counts.get((kind,'COMPLETED'),0),'failed:',counts.get((kind,'FAILED'),0),'review:',counts.get((kind,'UPLOAD_REVIEW'),0))

def select_jobs(manager, status=None, platform='both'):
    ps = PLATFORMS if platform == 'both' else (platform,)
    return [j for j in manager.get_all_jobs() if not status or (j['video_path'] and any(j[p+'_status']==status for p in ps))]

def publish(manager, jobs, platform, failed_only=False):
    import time
    from batch_runner import BatchVideoRunner
    from services.publishing_safety import platform_hold
    from services.restrictions import load
    runner = BatchVideoRunner()
    ps = PLATFORMS if platform == 'both' else (platform,)
    stop = Path(".pending-stop")
    queue_file = Path("database/pending_publish_queue.json")
    ids = sorted({j['id'] for j in jobs if j})
    queue_file.write_text(json.dumps({"ids":ids,"platform":platform}),encoding="utf-8")
    for job_id in ids:
        j = manager.get_job(job_id)
        for p in ps:
            if j['status'] != 'PROCESSING' and j['video_path'] and j[p+'_status']=='FAILED' and not j[p+'_id']:
                manager.retry_platform(job_id,p)
    notices = {}
    while not stop.exists():
        policy = load()
        runner.auto_publish = policy["YOUTUBE_PUBLISH_ALLOWED"]
        runner.instagram_auto_publish = policy["INSTAGRAM_PUBLISH_ALLOWED"]
        waiting = False
        for p in ps:
            if stop.exists():
                break
            if not policy[p.upper()+"_PUBLISH_ALLOWED"]:
                continue
            pending = []
            for job_id in ids:
                j = manager.get_job(job_id)
                if j['status'] != 'PROCESSING' and j['video_path'] and Path(j['video_path']).is_file() and j[p+'_status']=='PENDING' and not j[p+'_id']:
                    pending.append(j)
            if not pending:
                continue
            hold = platform_hold(p,policy)
            if hold:
                if notices.get(p) != hold:
                    print(f"{p}: {hold}; {len(pending)} selected videos pending",flush=True)
                    notices[p] = hold
                if not hold.startswith("paused"):
                    waiting = True
                continue
            waiting = True
            notices.pop(p,None)
            runner.process_job(pending[0],only_platform=p)
        if not waiting:
            print("No eligible selected uploads remain. Review paused, failed or uncertain uploads separately.",flush=True)
            break
        for _ in range(30):
            if stop.exists():
                break
            time.sleep(1)
    print("Publishing worker stopped; unfinished videos remain in the database.",flush=True)

def main():
    parser = argparse.ArgumentParser()
    for period in ('today','yesterday','weekly','monthly'):
        parser.add_argument('--'+period, action='store_true')
    for flag in ('failed','pending','review','retry-all'):
        parser.add_argument('--'+flag,nargs='?',const='both',choices=(*PLATFORMS,'both'))
    parser.add_argument('--publish',type=int,nargs='+')
    parser.add_argument('--resume-pending',action='store_true')
    parser.add_argument('--platform',choices=(*PLATFORMS,'both'),default='both')
    parser.add_argument('--queue-instagram',type=int)
    parser.add_argument('--retry',nargs=2)
    parser.add_argument('--export',choices=['csv'])
    parser.add_argument('--export-path',default='video_report.csv')
    args=parser.parse_args()
    manager=JobManager()
    for period in ('today','yesterday','weekly','monthly'):
        if getattr(args,period):
            report(manager,period)
    if args.queue_instagram is not None:
        print('Queued:',manager.queue_backfill(args.queue_instagram))
    if args.retry:
        print('Queued:',manager.retry_platform(int(args.retry[1]),args.retry[0]))
    if args.resume_pending:
        saved = json.loads(Path('database/pending_publish_queue.json').read_text(encoding='utf-8'))
        publish(manager,[manager.get_job(i) for i in saved['ids']],saved['platform'])
        return
    if args.retry_all or args.publish:
        jobs=select_jobs(manager,'FAILED',args.retry_all) if args.retry_all else [manager.get_job(i) for i in args.publish]
        publish(manager,jobs,args.retry_all or args.platform,bool(args.retry_all))
        return
    jobs=manager.get_all_jobs()
    for flag,status in [('failed','FAILED'),('pending','PENDING'),('review','UPLOAD_REVIEW')]:
        if getattr(args,flag):
            jobs=select_jobs(manager,status,getattr(args,flag))
            break
    if args.export:
        fields=['id','topic','status','video_path','youtube_status','instagram_status','youtube_id','instagram_id','created_at','updated_at']
        with open(args.export_path,'w',encoding='utf-8-sig',newline='') as out:
            writer=csv.DictWriter(out,fieldnames=fields,extrasaction='ignore')
            writer.writeheader()
            writer.writerows(jobs)
        print('Exported:',args.export_path)
    if any(getattr(args,p) for p in ('today','yesterday','weekly','monthly')) and not any(getattr(args,p) for p in ('failed','pending','review','export')):
        return
    print('Videos:',len(jobs))
    for j in jobs:
        print(f"{j['id']} | {j['status']} | {j['topic']} | YouTube={j['youtube_status']} | Instagram={j['instagram_status']} | {j['video_path'] or '-'}")
        for p in PLATFORMS:
            if j[p+'_error']:
                print(p, j[p+'_error'])

if __name__ == '__main__':
    main()
