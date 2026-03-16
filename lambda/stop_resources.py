"""
stop_resources.py
Stops all AWS resources tagged with AutoStop=true
Triggered by EventBridge on weekday evenings and Friday nights
"""

import boto3
import logging
import os

logger = logging.getLogger()
logger.setLevel(logging.INFO)

REGION      = os.environ.get('AWS_REGION', 'eu-west-2')
TAG_KEY     = os.environ.get('TAG_KEY', 'AutoStop')
TAG_VALUE   = os.environ.get('TAG_VALUE', 'true')
ENV_FILTER  = os.environ.get('ENVIRONMENTS', 'dev,staging,qa').split(',')

ec2  = boto3.client('ec2', region_name=REGION)
rds  = boto3.client('rds', region_name=REGION)
eks  = boto3.client('eks', region_name=REGION)
ecs  = boto3.client('ecs', region_name=REGION)


def stop_ec2_instances():
    response = ec2.describe_instances(Filters=[
        {'Name': f'tag:{TAG_KEY}', 'Values': [TAG_VALUE]},
        {'Name': 'instance-state-name', 'Values': ['running']}
    ])
    instance_ids = [
        i['InstanceId']
        for r in response['Reservations']
        for i in r['Instances']
    ]
    if instance_ids:
        ec2.stop_instances(InstanceIds=instance_ids)
        logger.info(f"Stopped EC2 instances: {instance_ids}")
    else:
        logger.info("No running EC2 instances to stop")
    return instance_ids


def stop_rds_instances():
    stopped = []
    response = rds.describe_db_instances()
    for db in response['DBInstances']:
        if db['DBInstanceStatus'] != 'available':
            continue
        tags = rds.list_tags_for_resource(ResourceName=db['DBInstanceArn'])['TagList']
        tag_map = {t['Key']: t['Value'] for t in tags}
        if tag_map.get(TAG_KEY) == TAG_VALUE:
            rds.stop_db_instance(DBInstanceIdentifier=db['DBInstanceIdentifier'])
            logger.info(f"Stopped RDS: {db['DBInstanceIdentifier']}")
            stopped.append(db['DBInstanceIdentifier'])
    return stopped


def scale_down_eks_nodegroups():
    scaled = []
    clusters = eks.list_clusters()['clusters']
    for cluster in clusters:
        nodegroups = eks.list_nodegroups(clusterName=cluster)['nodegroups']
        for ng in nodegroups:
            details = eks.describe_nodegroup(clusterName=cluster, nodegroupName=ng)['nodegroup']
            tags = details.get('tags', {})
            if tags.get(TAG_KEY) == TAG_VALUE:
                current = details['scalingConfig']['desiredSize']
                if current > 0:
                    # Save current desired count as a tag for restore
                    eks.tag_resource(
                        resourceArn=details['nodegroupArn'],
                        tags={'PreStopDesiredCount': str(current)}
                    )
                    eks.update_nodegroup_config(
                        clusterName=cluster,
                        nodegroupName=ng,
                        scalingConfig={'minSize': 0, 'desiredSize': 0}
                    )
                    logger.info(f"Scaled down EKS nodegroup {ng} in {cluster} (was {current})")
                    scaled.append(f"{cluster}/{ng}")
    return scaled


def lambda_handler(event, context):
    logger.info("Starting resource stop automation")
    results = {
        'ec2_stopped':          stop_ec2_instances(),
        'rds_stopped':          stop_rds_instances(),
        'eks_scaled_down':      scale_down_eks_nodegroups(),
    }
    logger.info(f"Stop automation complete: {results}")
    return {'statusCode': 200, 'body': results}
