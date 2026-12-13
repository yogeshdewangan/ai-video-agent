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
    from batch_runner import BatchVideoRunner
    runner = BatchVideoRunner()
    ps = PLATFORMS if platform == 'both' else (platform,)
    ps = tuple(p for p in ps if getattr(runner, 'auto_publish' if p=='youtube' else 'instagram_auto_publish'))
    runner.auto_publish = 'youtube' in ps
    runner.instagram_auto_publish = 'instagram' in ps
    for j in jobs:
        if not j: continue
        j = manager.get_job(j['id'])
        if j['status'] in ('PROCESSING','GENERATED'):
            print('Automation owns this job; retry after completion:',j['id'])
            continue
        if not j['video_path'] or not Path(j['video_path']).is_file():
            print('Missing video:',j['id'])
            continue
        eligible = False
        for p in ps:
            state = j[p+'_status']
            if state == 'FAILED' and not j[p+'_id']:
                eligible |= bool(manager.retry_platform(j['id'],p))
            elif state == 'PENDING' and not failed_only and not j[p+'_id']:
                eligible = True
        if eligible:
            runner.process_job(manager.get_job(j['id']))

def main():
    parser = argparse.ArgumentParser()
    for period in ('today','yesterday','weekly','monthly'):
        parser.add_argument('--'+period, action='store_true')
    for flag in ('failed','pending','review','retry-all'):
        parser.add_argument('--'+flag,nargs='?',const='both',choices=(*PLATFORMS,'both'))
    parser.add_argument('--publish',type=int,nargs='+')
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
