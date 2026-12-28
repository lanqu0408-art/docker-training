pipeline {
    agent any

    stages {
        stage('1. 检查 Docker 环境') {
            steps {
                sh 'docker --version'
            }
        }

        stage('2. 打包最新 Docker 镜像') {
            steps {
                sh 'docker build -t training-app:jenkins .'
            }
        }

        stage('3. 自动替换部署容器 (18000端口)') {
            steps {
                sh '''
                    docker rm -f my-app-jenkins || true
                    docker run -d --name my-app-jenkins \
                      -p 18000:8000 \
                      -e APP_ENV="Jenkins自动部署 (构建号 #${BUILD_NUMBER})" \
                      -v training-jenkins-data:/app/data \
                      training-app:jenkins
                '''
            }
        }

        stage('4. 检查容器存活状态') {
            steps {
                sh 'docker ps --filter "name=my-app-jenkins"'
            }
        }
    }
}
