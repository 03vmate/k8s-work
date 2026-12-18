#!/bin/bash
RELEASE=webapp
NAMESPACE=y76x67
CHART=./helm/webapp

if ! command -v helm > /dev/null; then
    echo "Helm is not installed."
    exit 1
fi

if helm status $RELEASE -n $NAMESPACE > /dev/null 2>&1; then
    echo "Release exists, upgrading..."
    helm upgrade $RELEASE $CHART -n $NAMESPACE
else
    echo "Release not found, installing..."
    helm install $RELEASE $CHART -n $NAMESPACE --create-namespace
fi

helm status $RELEASE -n $NAMESPACE
