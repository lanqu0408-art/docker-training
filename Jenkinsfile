pipeline {
    agent any

    parameters {
        choice(
            name: 'DEPLOY_ENV',
            choices: ['test', 'prod'],
            description: '选择发布环境：test = 测试环境 (18001端口，绿色免审批) | prod = 生产环境 (18000端口，蓝色需人工审批)'
        )
    }

    stages {
        stage('1. 打包目标环境镜像') {
            steps {
                script {
                    def targetEnv = params.DEPLOY_ENV ?: 'test'
                    echo "正在构建环境 [${targetEnv}] 的镜像..."
                    sh "docker build -t training-app:${targetEnv} ."
                }
            }
        }

        stage('2. 生产环境上线审批') {
            when {
                expression { return params.DEPLOY_ENV == 'prod' }
            }
            steps {
                timeout(time: 10, unit: 'MINUTES') {
                    input(
                        message: '⚠️ 即将发布到【正式生产环境 (18000端口)】，确认测试已通过并放行上线吗？',
                        ok: '确认放行上线'
                    )
                }
            }
        }

        stage('3. 自动分流部署容器') {
            steps {
                script {
                    def targetEnv = params.DEPLOY_ENV ?: 'test'
                    if (targetEnv == 'test') {
                        sh '''
                            docker rm -f my-app-test || true
                            docker run -d --name my-app-test \
                              -p 18001:8000 \
                              -e APP_ENV="🧪 测试环境 TESTING (构建号 #${BUILD_NUMBER})" \
                              -e THEME_COLOR="#059669" \
                              -v training-test-data:/app/data \
                              training-app:test
                        '''
                    } else {
                        sh '''
                            docker rm -f my-app-jenkins my-app-prod || true
                            docker run -d --name my-app-prod \
                              -p 18000:8000 \
                              -e APP_ENV="🚀 正式生产环境 PRODUCTION (构建号 #${BUILD_NUMBER})" \
                              -e THEME_COLOR="#1d4ed8" \
                              -v training-prod-data:/app/data \
                              training-app:prod
                        '''
                    }
                }
            }
        }

        stage('4. 查看当前各环境运行容器') {
            steps {
                sh 'docker ps --filter "name=my-app-"'
            }
        }
    }
}
