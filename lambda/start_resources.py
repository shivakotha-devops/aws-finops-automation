"""
start_resources.py
Starts all AWS resources tagged with AutoStop=true
Triggered by EventBridge on weekday mornings and Monday morning
"""

import boto3
import logging
import os

logger = logging.getLogger()
logger.setLevel(logging.INFO)

REGION    = os.environ.get('AWS_REGION', 'eu-west-2')
TAG_KEY   = os.environ.get('TAG_KEY', 'AutoStop')
TAG_VALUE = os.environ.get('TAG_VALUE', 'true')

ec2 = boto3.client('ec2', region_name=REGION)
rds = boto3.client('rds', region_name=REGION)
eks = boto3.client('eks', region_name=REGION)


def start_ec2_instances():
    response = ec2.describe_instances(Filters=[
        {'Name': f'tag:{TAG_KEY}', 'Values': [TAG_VALUE]},
        {'Name': 'instance-state-name', 'Values': ['stopped']}
    ])
    instance_ids = [
        i['InstanceId']
        for r in response['Reservations']
        for i in r['Instances']
    ]
    if instance_ids:
        ec2.start_instances(InstanceIds=instance_ids)
        logger.info(f"Started EC2 instances: {instance_ids}")
    else:
        logger.info("No stopped EC2 instances to start")
    return instance_ids


def start_rds_instances():
    started = []
    response = rds.describe_db_instances()
    for db in response['DBInstances']:
        if db['DBInstanceStatus'] != 'stopped':
            continue
        tags = rds.list_tags_for_resource(ResourceName=db['DBInstanceArn'])['TagList']
        tag_map = {t['Key']: t['Value'] for t in tags}
        if tag_map.get(TAG_KEY) == TAG_VALUE:
            rds.start_db_instance(DBInstanceIdentifier=db['DBInstanceIdentifier'])
            logger.info(f"Started RDS: {db['DBInstanceIdentifier']}")
            started.append(db['DBInstanceIdentifier'])
    return started


def scale_up_eks_nodegroups():
    scaled = []
    clusters = eks.list_clusters()['clusters']
    for cluster in clusters:
        nodegroups = eks.list_nodegroups(clusterName=cluster)['nodegroups']
        for ng in nodegroups:
            details = eks.describe_nodegroup(clusterName=cluster, nodegroupName=ng)['nodegroup']
            tags = details.get('tags', {})
            if tags.get(TAG_KEY) == TAG_VALUE and details['scalingConfig']['desiredSize'] == 0:
                # Restore previously saved desired count
                restore_count = int(tags.get('PreStopDesiredCount', '2'))
                eks.update_nodegroup_config(
                    clusterName=cluster,
                    nodegroupName=ng,
                    scalingConfig={
                        'minSize': 1,
                        'desiredSize': restore_count
                    }
                )
                logger.info(f"Scaled up EKS nodegroup {ng} in {cluster} to {restore_count}")
                scaled.append(f"{cluster}/{ng}")
    return scaled


def lambda_handler(event, context):
    logger.info("Starting resource start automation")
    results = {
        'ec2_started':     start_ec2_instances(),
        'rds_started':     start_rds_instances(),
        'eks_scaled_up':   scale_up_eks_nodegroups(),
    }
    logger.info(f"Start automation complete: {results}")
    return {'statusCode': 200, 'body': results}
